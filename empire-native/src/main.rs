mod app;
mod benchmark;
mod live;
mod renderer;
mod scene;

use std::path::PathBuf;

use anyhow::{Context, Result};
use clap::{Parser, ValueEnum};
use winit::event_loop::{ControlFlow, EventLoop};

#[derive(Clone, Copy, ValueEnum)]
enum Backend {
    Auto,
    Vulkan,
    Dx12,
}

impl Backend {
    fn flags(self) -> wgpu::Backends {
        match self {
            Self::Auto => wgpu::Backends::DX12 | wgpu::Backends::VULKAN,
            Self::Vulkan => wgpu::Backends::VULKAN,
            Self::Dx12 => wgpu::Backends::DX12,
        }
    }
}

#[derive(Parser)]
#[command(
    version,
    about = "Replay the recorded Blackwood Pass battle. Space pauses, drag pans, wheel zooms, R resets."
)]
struct Options {
    /// Directory containing scene.json, scene.bin and textures. Defaults to scene/ beside the EXE.
    #[arg(long)]
    scene: Option<PathBuf>,
    /// Run the historical 3v3 simulation and AI at 20 TPS. Enabled automatically in the live distribution.
    #[arg(long, conflicts_with = "playback")]
    live: bool,
    /// Use the packaged pose recording instead of a simulation worker.
    #[arg(long, conflicts_with = "runtime")]
    playback: bool,
    /// Directory containing the packaged node.exe and historical simulation host.
    #[arg(long)]
    runtime: Option<PathBuf>,
    /// Initial simulation tick (zero to play the game from the opening).
    #[arg(long, default_value_t = 7180, value_parser = clap::value_parser!(u32).range(0..=7180))]
    start_tick: u32,
    #[arg(long, value_enum, default_value = "auto")]
    backend: Backend,
    /// Write raw frame data and fixed-pose screenshots, then exit.
    #[arg(long, value_name = "OUTPUT_DIR")]
    benchmark: Option<PathBuf>,
    /// Export a fixed-phase 12 FPS preview separately from live timing.
    #[arg(long, value_name = "OUTPUT_DIR", conflicts_with = "benchmark")]
    film: Option<PathBuf>,
    /// Capture dimensions in physical pixels. Benchmark defaults match the historical 3v3 audit.
    #[arg(long, value_parser = clap::value_parser!(u32).range(64..=16384))]
    width: Option<u32>,
    #[arg(long, value_parser = clap::value_parser!(u32).range(64..=16384))]
    height: Option<u32>,
    /// Warmup duration in seconds, before the recorded camera clock resets.
    #[arg(long, default_value_t = 8, value_parser = clap::value_parser!(u32).range(1..=300))]
    warmup: u32,
    /// Timed duration. Defaults to the length of the camera recording.
    #[arg(long, value_parser = clap::value_parser!(u32).range(1..=3600))]
    seconds: Option<u32>,
    /// Request unsynchronized presentation for separate throughput measurements.
    #[arg(long)]
    no_vsync: bool,
}

impl Options {
    fn live_runtime(&self) -> Result<Option<PathBuf>> {
        if self.playback {
            return Ok(None);
        }
        if let Some(dir) = &self.runtime {
            return Ok(Some(dir.clone()));
        }
        let dir = std::env::current_exe()?.with_file_name("runtime");
        Ok((self.live || dir.is_dir()).then_some(dir))
    }

    fn size(&self) -> winit::dpi::PhysicalSize<u32> {
        let default = if self.benchmark.is_some() || self.film.is_some() {
            (1913, 1005)
        } else {
            (1280, 760)
        };
        (
            self.width.unwrap_or(default.0),
            self.height.unwrap_or(default.1),
        )
            .into()
    }

    fn scene_dir(&self) -> Result<PathBuf> {
        if let Some(dir) = &self.scene {
            return Ok(dir.clone());
        }
        let executable = std::env::current_exe().context("locate executable")?;
        Ok(executable.with_file_name("scene"))
    }
}

fn main() -> Result<()> {
    let mut app = app::App::new(Options::parse());
    let events = EventLoop::new()?;
    events.set_control_flow(ControlFlow::Poll);
    events.run_app(&mut app)?;
    app.result()
}
