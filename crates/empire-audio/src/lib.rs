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
        let (send, receive) = mpsc::sync_channel(2);
        let start_tick = std::env::var("EMPIRE_AUDIO_PROBE_START_TICK")
            .ok()
            .and_then(|v| v.parse().ok());
        match thread::Builder::new()
            .name("battlefield-audio".into())
            .spawn(move || control(receive, voices, root))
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
    let (generation, view) = host.sample_with_generation();
    let session = input.enter(host.instance_id(), generation, presentation.as_deref());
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
    branch: Option<(u64, u64)>,
    session: u64,
    feedback: feedback::Feedback,
    pending: Vec<String>,
}

impl InputSounds {
    fn enter(
        &mut self,
        host: u64,
        generation: u64,
        presentation: Option<&InputPresentation>,
    ) -> u64 {
        // The first new frame may precede publication of its map by a frame.
        // Bevy change ticks would restart the score and ambience twice.
        let branch = (host, generation);
        if self.branch.replace(branch).is_some_and(|old| old != branch) {
            self.session = self.session.wrapping_add(1);
            self.pending.clear();
            if let Some(presentation) = presentation {
                self.feedback.reset(presentation);
            } else {
                self.feedback = feedback::Feedback::default();
            }
        }
        self.session
    }
}

fn control(receive: Receiver<Message>, mut voices: Voices, root: PathBuf) {
    let mut output = voices::Output::new();
    voices.service_output(&mut output);
    let mut score = CueDeck::load(&root);
    let start = Instant::now();
    let mut previous = start;
    let mut scene = Scene::default();
    let mut stats: Option<ControlWindow> = None;
    loop {
        // In the lobby no world snapshots are sent. Check the device without
        // making the first click after reconnect wait for a second gesture.
        let message = receive.recv_timeout(std::time::Duration::from_secs(1));
        if matches!(message, Err(mpsc::RecvTimeoutError::Disconnected)) {
            break;
        }
        voices.service_output(&mut output);
        let Ok(message) = message else { continue };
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
fn load_resets_voices_once_and_preserves_new_unsent_cues() {
    let mut input = InputSounds::default();
    let first = input.enter(1, 0, None);
    input.pending.push("order.move".into());
    let restored = input.enter(1, 1, None);
    assert_ne!(first, restored);
    assert!(input.pending.is_empty());
    input.pending.push("ui.click".into());
    assert_eq!(input.enter(1, 1, None), restored);
    assert_eq!(input.pending, ["ui.click"]);
    assert_ne!(input.enter(1, 1 + (1 << 32), None), restored);
}

#[cfg(test)]
#[test]
fn map_notification_is_not_a_second_session_but_a_new_host_is() {
    fn host() -> HostRuntime {
        empire_host::fake::spawn(10, Default::default(), true)
            .unwrap()
            .into()
    }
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
        .add_systems(Last, sample);
    let session = |app: &mut App| {
        app.update();
        let Message::Frame(frame) = receive.try_recv().unwrap() else {
            panic!("expected an audio frame");
        };
        frame.session
    };
    app.update(); // Lobby to game
    app.insert_resource(host());
    let first = session(&mut app);
    app.world_mut().resource_mut::<HostRuntime>().set_changed();
    assert_eq!(session(&mut app), first);
    app.insert_resource(host()); // Hot replacement at the same tick
    let second = session(&mut app);
    assert_ne!(second, first);
    app.world_mut().remove_resource::<HostRuntime>();
    app.update(); // Back through the lobby
    app.insert_resource(host());
    assert_ne!(session(&mut app), second);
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
        .insert_resource(PlayerSettings::default().merged(&serde_json::json!({"effects":0})))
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
