use std::{
    path::PathBuf,
    sync::Arc,
    time::{Duration, Instant},
};

use anyhow::{anyhow, bail, Context, Result};
use serde_json::{json, Value};
use winit::{
    application::ApplicationHandler,
    dpi::{PhysicalPosition, PhysicalSize},
    event::{ElementState, MouseButton, MouseScrollDelta, WindowEvent},
    event_loop::ActiveEventLoop,
    keyboard::{KeyCode, PhysicalKey},
    window::{Window, WindowId},
};

use crate::{
    benchmark::{Action, Benchmark},
    live::LiveGame,
    renderer::Renderer,
    scene::Scene,
    Options,
};

struct ReplayWindow {
    window: Arc<Window>,
    renderer: Renderer,
    duration: f32,
    benchmark: Option<Benchmark>,
    live: Option<LiveGame>,
    sim_elapsed: Duration,
    film: Option<(PathBuf, u32)>,
    meta: Value,
    clock: Instant,
    phase: f32,
    paused: bool,
    offset: [f32; 2],
    zoom: f32,
    ortho_height: f32,
    dragging: bool,
    cursor: Option<PhysicalPosition<f64>>,
    last_title: Instant,
}

pub struct App {
    options: Options,
    started: Instant,
    replay: Option<ReplayWindow>,
    error: Option<anyhow::Error>,
}

impl App {
    pub fn new(options: Options) -> Self {
        Self {
            options,
            started: Instant::now(),
            replay: None,
            error: None,
        }
    }

    pub fn result(self) -> Result<()> {
        self.error.map_or(Ok(()), Err)
    }

    fn open(&self, events: &ActiveEventLoop) -> Result<ReplayWindow> {
        let benchmark = self.options.benchmark.is_some() || self.options.film.is_some();
        let size = self.options.size();
        let mut attrs = Window::default_attributes()
            .with_title("代号：帝国 · 黑林隘道")
            .with_inner_size(size)
            .with_decorations(!benchmark)
            .with_resizable(!benchmark);
        if benchmark {
            if let Some(monitor) = events.primary_monitor() {
                attrs = attrs.with_position(monitor.position());
            }
        }
        let window = Arc::new(events.create_window(attrs)?);
        let scene_dir = self.options.scene_dir()?;
        let runtime_dir = self.options.live_runtime()?;
        let scene = if runtime_dir.is_some() {
            Scene::load_live(&scene_dir)
        } else {
            Scene::load(&scene_dir)
        }
        .with_context(|| format!("open replay at {}", scene_dir.display()))?;
        let duration = scene.duration;
        let ortho_height = scene.camera_height;
        if !duration.is_finite() || duration <= 0.0 {
            bail!("scene has invalid camera duration");
        }
        let mut meta = json!({
            "appVersion": env!("CARGO_PKG_VERSION"), "scene": scene.name, "tick": scene.tick,
            "stateHash": scene.state_hash, "fixtureSha256": scene.fixture_sha256,
            "entityCount": scene.entity_count, "sceneSeconds": duration,
            "terrainVariant": scene.terrain_variant, "sourceRevision": scene.source_revision,
            "scope": "native playback of recorded entities and poses; 2048 directional shadows refreshed at 8 Hz",
            "vsync": !self.options.no_vsync, "viewport": [size.width, size.height],
            "cpuScope": "after surface acquire through queue.submit, includes animation, uploads and command recording",
            "cameraPoses": {"start":scene.camera_target(0.0),"turn":scene.camera_target(duration*0.5),
                "offset":scene.camera_offset,"orthoHeight":scene.camera_height},
        });
        let mut renderer = pollster::block_on(Renderer::new(
            window.clone(),
            scene,
            self.options.backend.flags(),
            !self.options.no_vsync,
        ))
        .map_err(|e| anyhow!("{e}"))?;
        let live = runtime_dir
            .as_deref()
            .map(|dir| {
                LiveGame::open(
                    dir,
                    self.options.start_tick,
                    self.options.benchmark.is_some(),
                    duration,
                )
            })
            .transpose()?;
        if let Some(game) = &live {
            game.show_origin(&mut renderer)?;
            let origin = game.origin();
            meta["tick"] = origin["startTick"].clone();
            meta["stateHash"] = origin["startHash"].clone();
            meta["scope"] = json!("native renderer, historical full-map 20 TPS simulation and decision-making AI on an independent bundled V8 worker");
            if self.options.film.is_some() {
                meta["simulation"] = origin;
                meta["indices"] = json!([]);
            }
        }
        meta["adapter"] = json!(renderer.adapter.name);
        meta["backend"] = json!(format!("{:?}", renderer.adapter.backend));
        meta["surfaceFormat"] = json!(format!("{:?}", renderer.surface_format));
        meta["presentMode"] = json!(format!("{:?}", renderer.present_mode));
        meta["monitorHz"] = json!(window
            .current_monitor()
            .and_then(|m| m.refresh_rate_millihertz())
            .map(|n| n as f64 / 1000.0));
        meta["timingSource"] = json!("winit redraw callback start-to-start");
        println!(
            "{} on {} ({:?}), {}×{}, {:?}",
            meta["scene"],
            renderer.adapter.name,
            renderer.adapter.backend,
            window.inner_size().width,
            window.inner_size().height,
            renderer.present_mode
        );
        let bench = self
            .options
            .benchmark
            .as_ref()
            .map(|out| {
                Benchmark::new(
                    out,
                    self.options.warmup,
                    self.options.seconds.map(|s| s as f32).unwrap_or(duration),
                )
            })
            .transpose()?;
        if let Some(directory) = &self.options.film {
            std::fs::create_dir_all(directory)?;
            if directory.join("frame-000.png").exists() {
                bail!("film already exists in {}", directory.display());
            }
        }
        let now = Instant::now();
        Ok(ReplayWindow {
            window,
            renderer,
            live,
            sim_elapsed: Duration::ZERO,
            duration,
            benchmark: bench,
            film: self.options.film.clone().map(|p| (p, 0)),
            meta,
            clock: now,
            phase: 0.0,
            paused: false,
            offset: [0.0; 2],
            zoom: 1.0,
            ortho_height,
            dragging: false,
            cursor: None,
            last_title: now,
        })
    }

    fn fail(&mut self, events: &ActiveEventLoop, error: anyhow::Error) {
        self.error = Some(error);
        events.exit();
    }
}

impl ReplayWindow {
    fn redraw(&mut self, started: Instant) -> Result<bool> {
        let now = Instant::now();
        let size = self.window.inner_size();
        if size.width == 0 || size.height == 0 {
            if self.benchmark.is_some() {
                bail!("benchmark window minimized");
            }
            return Ok(false);
        }
        if let Some((path, index)) = &mut self.film {
            let phase = *index as f32 / 12.0;
            if phase >= self.duration {
                self.meta["fps"] = json!(12);
                self.meta["frames"] = json!(*index);
                self.meta["imageSize"] = json!([960, 504]);
                self.meta["phaseRule"] = json!("frame index / 12 seconds");
                self.meta["timingSource"] = json!("fixed phase offline export");
                std::fs::write(
                    path.join("film.json"),
                    serde_json::to_vec_pretty(&self.meta)?,
                )?;
                return Ok(true);
            }
            if let Some(game) = &mut self.live {
                game.step_to(
                    &mut self.renderer,
                    game.start_tick() + (*index * 20 / 12),
                    true,
                )?;
                self.meta["indices"]
                    .as_array_mut()
                    .expect("film frame index")
                    .push(json!({"index":*index,"tick":game.tick,"hash":game.state_hash()}));
            }
            let frame = self
                .renderer
                .draw(phase, [0.0; 2], 1.0, true)
                .map_err(|e| anyhow!("{e}"))?;
            let rgba = image::RgbaImage::from_raw(
                size.width,
                size.height,
                frame.image.context("film readback missing")?,
            )
            .context("invalid film image dimensions")?;
            let small =
                image::imageops::resize(&rgba, 960, 504, image::imageops::FilterType::Lanczos3);
            small.save(path.join(format!("frame-{index:03}.png")))?;
            *index += 1;
        } else if let Some(bench) = &mut self.benchmark {
            if self.meta["viewport"] != json!([size.width, size.height]) {
                bail!(
                    "requested pixel viewport {}, actual {}×{}",
                    self.meta["viewport"],
                    size.width,
                    size.height
                );
            }
            let action = bench.action(now, self.duration);
            match action {
                Action::Warm(s) | Action::Measure(s) => {
                    if matches!(action, Action::Measure(_)) {
                        if let Some(game) = &mut self.live {
                            let elapsed = bench.elapsed(now);
                            game.run_clock(now, elapsed, game.tick_for(bench.duration()))?;
                            game.step_to(&mut self.renderer, game.tick_for(elapsed), false)?;
                        }
                    }
                    let frame = self
                        .renderer
                        .draw(s, [0.0; 2], 1.0, false)
                        .map_err(|e| anyhow!("{e}"))?;
                    if self.meta["coldStartMs"].is_null() {
                        self.meta["coldStartMs"] = json!(started.elapsed().as_secs_f64() * 1000.0);
                    }
                    if matches!(action, Action::Measure(_)) {
                        bench.sample(now, s, &frame, self.live.as_ref().map(|g| g.tick));
                    }
                }
                Action::Picture(label, s) => {
                    if let Some(game) = &mut self.live {
                        if label == "near" {
                            game.finish_interval(&mut self.renderer, bench.elapsed(now))?;
                            self.meta["simulation"] = game.report();
                        } else {
                            game.step_to(
                                &mut self.renderer,
                                game.start_tick() + (s * 20.).round() as u32,
                                true,
                            )?;
                        }
                        game.picture(&mut self.renderer, label == "far")?;
                    }
                    let frame = self
                        .renderer
                        .draw(s, [0.0; 2], 1.0, true)
                        .map_err(|e| anyhow!("{e}"))?;
                    self.meta["captureGpuMs"][label] = json!(frame.gpu_ms);
                    bench.picture(
                        label,
                        size.width,
                        size.height,
                        &frame.image.context("frame readback missing")?,
                    )?;
                }
                Action::Done => {
                    bench.finish(self.meta.take())?;
                    return Ok(true);
                }
            }
        } else {
            if !self.paused {
                let elapsed = now.duration_since(self.clock);
                self.phase = (self.phase + elapsed.as_secs_f32()) % self.duration;
                self.sim_elapsed += elapsed;
            }
            if let Some(game) = &mut self.live {
                if !self.paused {
                    game.run_clock(now, self.sim_elapsed, u32::MAX)?;
                }
                game.step_to(&mut self.renderer, game.tick_for(self.sim_elapsed), false)?;
            }
            self.renderer
                .draw(self.phase, self.offset, self.zoom, false)
                .map_err(|e| anyhow!("{e}"))?;
            if self.last_title.elapsed().as_millis() >= 300 {
                let status = if self.paused {
                    "暂停"
                } else if self.live.is_some() {
                    "实时 3v3"
                } else {
                    "回放"
                };
                let tick = self
                    .live
                    .as_ref()
                    .map(|g| format!("  |  tick {}", g.tick))
                    .unwrap_or_default();
                self.window.set_title(&format!("代号：帝国 · 黑林隘道  |  {status}  {:.1} / {:.0} s{tick}  |  空格暂停 · 拖动平移 · 滚轮缩放 · R 复位", self.phase, self.duration));
                self.last_title = now;
            }
        }
        self.clock = now;
        Ok(false)
    }

    fn move_cursor(&mut self, position: PhysicalPosition<f64>) {
        let previous = self.cursor.replace(position);
        if !self.dragging {
            return;
        }
        if let Some(previous) = previous {
            let unit = std::f32::consts::FRAC_1_SQRT_2 * self.zoom * self.ortho_height
                / self.window.inner_size().height.max(1) as f32;
            let dx = (position.x - previous.x) as f32 * unit;
            let dy = (position.y - previous.y) as f32 * unit * 1.65;
            self.offset[0] -= dx + dy;
            self.offset[1] += dx - dy;
        }
    }
}

impl ApplicationHandler for App {
    fn resumed(&mut self, events: &ActiveEventLoop) {
        if self.replay.is_some() {
            return;
        }
        match self.open(events) {
            Ok(r) => {
                r.window.request_redraw();
                self.replay = Some(r);
            }
            Err(e) => self.fail(events, e),
        }
    }

    fn window_event(&mut self, events: &ActiveEventLoop, _: WindowId, event: WindowEvent) {
        let Some(r) = &mut self.replay else {
            return;
        };
        match event {
            WindowEvent::CloseRequested => {
                if r.benchmark.is_some() || r.film.is_some() {
                    self.fail(events, anyhow!("capture interrupted"));
                } else {
                    events.exit();
                }
            }
            WindowEvent::Resized(PhysicalSize { width, height }) if width > 0 && height > 0 => {
                r.renderer.resize(width, height);
            }
            WindowEvent::RedrawRequested => match r.redraw(self.started) {
                Ok(true) => events.exit(),
                Ok(false) => r.window.request_redraw(),
                Err(e) => self.fail(events, e),
            },
            _ if r.benchmark.is_some() || r.film.is_some() => {}
            WindowEvent::Focused(false) | WindowEvent::CursorLeft { .. } => {
                r.dragging = false;
                r.cursor = None;
            }
            WindowEvent::CursorMoved { position, .. } => r.move_cursor(position),
            WindowEvent::MouseInput {
                state,
                button: MouseButton::Left | MouseButton::Middle,
                ..
            } => {
                r.dragging = state == ElementState::Pressed;
            }
            WindowEvent::MouseWheel { delta, .. } => {
                let lines = match delta {
                    MouseScrollDelta::LineDelta(_, y) => y,
                    MouseScrollDelta::PixelDelta(p) => p.y as f32 / 100.0,
                };
                r.zoom = (r.zoom * 0.87_f32.powf(lines)).clamp(0.35, 3.5);
            }
            WindowEvent::KeyboardInput { event, .. }
                if event.state == ElementState::Pressed && !event.repeat =>
            {
                match event.physical_key {
                    PhysicalKey::Code(KeyCode::Space) => {
                        r.paused = !r.paused;
                        if r.paused {
                            if let Some(game) = &mut r.live {
                                game.pause_clock();
                            }
                        }
                        r.clock = Instant::now();
                    }
                    PhysicalKey::Code(KeyCode::KeyR) => {
                        r.phase = 0.0;
                        r.offset = [0.0; 2];
                        r.zoom = 1.0;
                        r.clock = Instant::now();
                    }
                    PhysicalKey::Code(KeyCode::Escape) => events.exit(),
                    _ => {}
                }
            }
            _ => {}
        }
    }
}
