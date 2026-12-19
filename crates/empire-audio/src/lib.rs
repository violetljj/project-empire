#![forbid(unsafe_code)]
//! Camera-relative sound for the desktop battlefield.

mod cues;
mod events;
mod feedback;
mod probe;
mod scene;
mod spatial;
mod speech;
mod terrain;
mod voices;

use std::{
    path::PathBuf,
    sync::mpsc::{self, Receiver, SyncSender, TrySendError},
    thread::{self, JoinHandle},
    time::Instant,
};

use bevy::{camera::RenderTarget, prelude::*};
use empire_client_core::{
    HostRuntime, InputPresentation, PlayerSettings, presentation::HudAudioCue,
};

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
                app.add_message::<HudAudioCue>();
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
    Lobby {
        name: String,
        settings: PlayerSettings,
        now: Instant,
    },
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
    presentation: Option<Res<InputPresentation>>,
    settings: Option<Res<PlayerSettings>>,
    mut hud: MessageReader<HudAudioCue>,
    mut input: Local<InputSounds>,
) {
    let start = Instant::now();
    let control = &mut *control;
    let Some(send) = &control.send else { return };
    let settings = settings.as_deref().copied().unwrap_or_default();
    let Some(host) = host else {
        // The lobby has no simulation or camera. Don't wake the mixer while idle,
        // or replay a backlog of clicks after a slow page load.
        if let Some(cue) = hud.read().last() {
            let _ = send.try_send(Message::Lobby {
                name: cue.0.clone(),
                settings,
                now: start,
            });
        }
        return;
    };
    if let Some(report) = control.report.take()
        && let Err(TrySendError::Full(Message::Report(report))) =
            send.try_send(Message::Report(report))
    {
        control.report = Some(report);
    }
    let view = host.sample_view();
    let session = u64::from(host.last_changed().get());
    if input
        .session
        .replace(session)
        .is_some_and(|old| old != session)
    {
        input.pending.clear();
        if let Some(presentation) = &presentation {
            input.feedback.reset(presentation);
        }
    }
    let mut reply = None;
    if let Some(presentation) = &presentation {
        let [selection, order, speech] = input.feedback.sample(presentation, &view.current, start);
        reply = speech;
        input
            .pending
            .extend([selection, order].into_iter().flatten().map(str::to_owned));
    }
    input.pending.extend(hud.read().map(|cue| cue.0.clone()));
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
        session,
        input_sounds: std::mem::take(&mut input.pending),
        reply,
        now: start,
        measure: control.window.is_some(),
        settings,
    });
    let result = send.try_send(message);
    let dropped = result.is_err();
    if let Err(TrySendError::Full(Message::Frame(frame))) = result {
        // A newer world snapshot can replace a dropped one, but a one-shot cannot be resampled.
        input.pending = frame.input_sounds;
    }
    if let Some(window) = &mut control.window
        && window.frame(tick, start, dropped)
    {
        control.report = control.window.take();
    }
}

#[derive(Default)]
struct InputSounds {
    session: Option<u64>,
    feedback: feedback::Feedback,
    pending: Vec<String>,
}

fn control(receive: Receiver<Message>, mut voices: Voices, mut score: CueDeck) {
    let start = Instant::now();
    let mut previous = start;
    let mut scene = Scene::default();
    let mut stats: Option<ControlWindow> = None;
    for message in receive {
        match message {
            Message::Lobby {
                name,
                settings,
                now,
            } => {
                voices.settings = settings;
                voices.begin(now.saturating_duration_since(start).as_secs_f64());
                voices.shot(&name, 1., 0.);
                voices.end();
            }
            Message::Frame(frame) => {
                let begin = Instant::now();
                let now = frame.now.saturating_duration_since(start).as_secs_f64();
                let dt = frame.now.saturating_duration_since(previous).as_secs_f32();
                previous = frame.now;
                voices.settings = frame.settings;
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

#[cfg(test)]
#[test]
fn lobby_forwards_one_gesture_with_player_levels_without_a_world() {
    let (send, receive) = mpsc::sync_channel(2);
    let mut app = App::new();
    app.add_message::<HudAudioCue>()
        .insert_resource(AudioControl {
            send: Some(send),
            worker: None,
            start_tick: None,
            window: None,
            report: None,
        })
        .insert_resource(PlayerSettings {
            effects: 0.,
            ..default()
        })
        .add_systems(Last, sample);
    app.update();
    assert!(receive.try_recv().is_err());
    app.world_mut()
        .write_message(HudAudioCue("ui.click".into()));
    app.world_mut().write_message(HudAudioCue("ui.page".into()));
    app.update();
    let Message::Lobby { name, settings, .. } = receive.try_recv().unwrap() else {
        panic!("expected a lobby gesture");
    };
    assert_eq!(name, "ui.page");
    assert_eq!(settings.gain("ui"), 0.);
    app.update();
    assert!(receive.try_recv().is_err());
}
