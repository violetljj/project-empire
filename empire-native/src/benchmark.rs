use std::{
    fs::{self, File},
    io::{BufWriter, Write},
    path::{Path, PathBuf},
    time::{Duration, Instant},
};

use crate::renderer::FrameResult;
use anyhow::{bail, Context, Result};
use image::ColorType;
use serde::Serialize;
use serde_json::{json, Value};

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Sample {
    phase: f32,
    #[serde(skip_serializing_if = "Option::is_none")]
    sim_tick: Option<u32>,
    frame_ms: Option<f64>,
    cpu_ms: f64,
    acquire_ms: f64,
    draws: u32,
    triangles: u64,
}

pub enum Action {
    Warm(f32),
    Measure(f32),
    Picture(&'static str, f32),
    Done,
}

pub struct Benchmark {
    out: PathBuf,
    warmup: Duration,
    duration: Duration,
    warmed_at: Instant,
    start: Option<Instant>,
    previous: Option<Instant>,
    pictures: usize,
    samples: Vec<Sample>,
}

impl Benchmark {
    pub fn new(out: &Path, warmup: u32, seconds: f32) -> Result<Self> {
        fs::create_dir_all(out).with_context(|| format!("create {}", out.display()))?;
        if ["run.json", "near.png", "far.png"]
            .iter()
            .any(|name| out.join(name).exists())
        {
            bail!(
                "existing measurements in {}. Choose a new output directory",
                out.display()
            );
        }
        Ok(Self {
            out: out.into(),
            warmup: Duration::from_secs(warmup.into()),
            duration: Duration::from_secs_f32(seconds),
            warmed_at: Instant::now(),
            start: None,
            previous: None,
            pictures: 0,
            samples: Vec::new(),
        })
    }

    pub fn action(&mut self, now: Instant, loop_seconds: f32) -> Action {
        let warming = now.duration_since(self.warmed_at);
        if warming < self.warmup {
            return Action::Warm(warming.as_secs_f32() % loop_seconds);
        }
        let start = *self.start.get_or_insert(now);
        let elapsed = now.duration_since(start);
        if elapsed < self.duration {
            Action::Measure(elapsed.as_secs_f32() % loop_seconds)
        } else {
            match self.pictures {
                0 => Action::Picture("near", 0.0),
                1 => Action::Picture("far", loop_seconds * 0.5),
                _ => Action::Done,
            }
        }
    }

    pub fn elapsed(&self, now: Instant) -> Duration {
        self.start
            .map(|start| now.duration_since(start).min(self.duration))
            .unwrap_or_default()
    }

    pub fn duration(&self) -> Duration {
        self.duration
    }

    pub fn sample(&mut self, now: Instant, phase: f32, frame: &FrameResult, sim_tick: Option<u32>) {
        let frame_ms = self
            .previous
            .replace(now)
            .map(|last| (now - last).as_secs_f64() * 1000.0);
        self.samples.push(Sample {
            phase,
            sim_tick,
            frame_ms,
            cpu_ms: frame.cpu_ms,
            acquire_ms: frame.acquire_ms,
            draws: frame.draws,
            triangles: frame.triangles,
        });
    }

    pub fn picture(&mut self, label: &str, width: u32, height: u32, rgba: &[u8]) -> Result<()> {
        image::save_buffer(
            self.out.join(format!("{label}.png")),
            rgba,
            width,
            height,
            ColorType::Rgba8,
        )?;
        self.pictures += 1;
        Ok(())
    }

    pub fn finish(&self, mut meta: Value) -> Result<()> {
        let mut times = self
            .samples
            .iter()
            .filter_map(|s| s.frame_ms)
            .collect::<Vec<_>>();
        if times.len() < 2 {
            bail!("too few frames to measure this replay");
        }
        let total_ms: f64 = times.iter().sum();
        let fps = 1000.0 * times.len() as f64 / total_ms;
        times.sort_by(f64::total_cmp);
        let percentile = |p: f64| times[(times.len() as f64 * p).ceil() as usize - 1];
        meta["warmupSeconds"] = json!(self.warmup.as_secs_f64());
        meta["seconds"] = json!(self.duration.as_secs_f64());
        meta["timingScope"] = json!("RedrawRequested start-to-start wall clock (application cadence). Screenshot readbacks occur after sampling.");
        meta["frames"] = serde_json::to_value(&self.samples)?;
        meta["pictures"] = json!({"near":"near.png","far":"far.png"});
        meta["summary"] = json!({
            "frames": self.samples.len(), "intervals": times.len(), "fps": fps,
            "p50Ms": percentile(0.50), "p95Ms": percentile(0.95), "p99Ms": percentile(0.99),
            "worstMs": times.last(), "over33_3": times.iter().filter(|&&ms| ms > 33.3).count(),
            "over50": times.iter().filter(|&&ms| ms > 50.0).count(),
        });
        let mut output = BufWriter::new(File::create(self.out.join("run.json"))?);
        serde_json::to_writer(&mut output, &meta)?;
        output.flush()?;
        println!(
            "{}: {:.1} FPS, P95 {:.2} ms, P99 {:.2} ms",
            self.out.display(),
            fps,
            percentile(0.95),
            percentile(0.99)
        );
        Ok(())
    }
}
