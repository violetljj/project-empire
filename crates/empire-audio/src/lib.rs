#![forbid(unsafe_code)]
//! Camera-relative sound for the desktop battlefield.

mod cues;
mod events;
mod probe;
mod scene;
mod spatial;
mod terrain;
mod voices;

use std::{
    path::PathBuf,
    sync::mpsc::{self, Receiver, SyncSender, TrySendError},
    thread::{self, JoinHandle},
    time::Instant,
};

use bevy::{camera::RenderTarget, prelude::*};
use empire_client_core::HostRuntime;

use cues::CueDeck;
use probe::{ControlWindow, MainWindow};
use scene::{Frame, Scene};
use spatial::Listener;
use voices::Voices;

pub struct BattlefieldAudioPlugin;

impl Plugin for BattlefieldAudioPlugin {
    fn build(&self, app: &mut App) {
        if std::env::var("EMPIRE_AUDIO").as_deref() == Ok("0") {
            return;
        }
        let root = audio_root();
        let voices = Voices::load(&root);
        voices.install_output(app);
        let (send, receive) = mpsc::sync_channel(2);
        let start_tick = std::env::var("EMPIRE_AUDIO_PROBE_START_TICK")
            .ok()
            .and_then(|v| v.parse().ok());
        match thread::Builder::new()
            .name("battlefield-audio".into())
            .spawn(move || control(receive, voices, CueDeck::load(&root)))
        {
            Ok(worker) => {
                app.insert_resource(AudioControl {
                    send: Some(send),
                    worker: Some(worker),
                    start_tick,
                    window: None,
                    report: None,
                });
                app.add_systems(Last, sample);
            }
            Err(e) => warn!("Could not start battlefield audio: {e}"),
        }
    }
}

fn audio_root() -> PathBuf {
    if let Some(root) = std::env::var_os("BEVY_ASSET_ROOT") {
        return PathBuf::from(root).join("assets/audio");
    }
    if let Ok(exe) = std::env::current_exe()
        && let Some(dir) = exe.parent()
        && dir.join("assets/audio").is_dir()
    {
        return dir.join("assets/audio");
    }
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../empire-client/assets/audio")
}

enum Message {
    Frame(Frame),
    Report(MainWindow),
}

#[derive(Resource)]
struct AudioControl {
    send: Option<SyncSender<Message>>,
    worker: Option<JoinHandle<()>>,
    start_tick: Option<u32>,
    window: Option<MainWindow>,
    report: Option<MainWindow>,
}

impl Drop for AudioControl {
    fn drop(&mut self) {
        drop(self.send.take());
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }
}

fn sample(
    host: Option<Res<HostRuntime>>,
    cameras: Query<(&Camera, &GlobalTransform, &RenderTarget), With<Camera3d>>,
    mut control: ResMut<AudioControl>,
) {
    let start = Instant::now();
    let Some(host) = host else { return };
    let control = &mut *control;
    let Some(send) = &control.send else { return };
    if let Some(report) = control.report.take()
        && let Err(TrySendError::Full(Message::Report(report))) =
            send.try_send(Message::Report(report))
    {
        control.report = Some(report);
    }
    let view = host.sample_view();
    let tick = view.current.tick;
    if control
        .start_tick
        .is_some_and(|threshold| tick >= threshold)
    {
        control.start_tick = None;
        control.window = Some(MainWindow::new(tick, start));
    }
    let listener = cameras
        .iter()
        .filter(|(camera, _, target)| camera.is_active && matches!(target, RenderTarget::Window(_)))
        .max_by_key(|(camera, _, _)| camera.order)
        .and_then(|(camera, pose, _)| Listener::capture(camera, pose));
    let message = Message::Frame(Frame {
        previous: view.previous,
        current: view.current,
        listener,
        session: u64::from(host.last_changed().get()),
        now: start,
        measure: control.window.is_some(),
    });
    let dropped = send.try_send(message).is_err();
    if let Some(window) = &mut control.window
        && window.frame(tick, start, dropped)
    {
        control.report = control.window.take();
    }
}

fn control(receive: Receiver<Message>, mut voices: Voices, mut score: CueDeck) {
    let start = Instant::now();
    let mut previous = start;
    let mut scene = Scene::default();
    let mut stats: Option<ControlWindow> = None;
    for message in receive {
        match message {
            Message::Frame(frame) => {
                let begin = Instant::now();
                let now = frame.now.saturating_duration_since(start).as_secs_f64();
                let dt = frame.now.saturating_duration_since(previous).as_secs_f32();
                previous = frame.now;
                voices.begin(now);
                if frame.measure && stats.is_none() {
                    voices.peak = voices.active_count();
                    voices.limited.values_mut().for_each(|count| *count = 0);
                    stats = Some(ControlWindow::default());
                }
                let measure = frame.measure;
                scene.mix(
                    frame,
                    &mut voices,
                    &mut score,
                    now,
                    dt,
                    stats.as_mut().filter(|_| measure),
                );
                voices.end();
                if measure && let Some(stats) = &mut stats {
                    stats.times.push(begin.elapsed());
                }
            }
            Message::Report(main) => stats.take().unwrap_or_default().report(main, &voices),
        }
    }
}
