//! PCM voices on the output device already owned by Bevy's AudioPlugin.
use std::{
    fs::File,
    path::{Path, PathBuf},
    sync::{
        Arc, OnceLock,
        atomic::{AtomicBool, AtomicU32, Ordering::Relaxed},
        mpsc::{self, Receiver, Sender},
    },
    time::Duration,
};

use bevy::{
    audio::{AddAudioSource, Decodable},
    prelude::*,
};
use rodio::{
    ChannelCount, Decoder, SampleRate, Source,
    mixer::{self, Mixer, MixerSource},
};

const RATE: u32 = 48_000;
const HZ: SampleRate = SampleRate::new(RATE).expect("nonzero sample rate");
const STEREO: ChannelCount = ChannelCount::new(2).expect("stereo");

#[derive(Asset, TypePath)]
struct GameOutput(Arc<OnceLock<Mixer>>);

/// A Bevy sink stays alive across empty stretches of the mixer.
struct OutputStream(MixerSource);

impl Iterator for OutputStream {
    type Item = f32;
    fn next(&mut self) -> Option<f32> {
        Some(self.0.next().unwrap_or(0.))
    }
}

impl Source for OutputStream {
    fn current_span_len(&self) -> Option<usize> {
        None
    }
    fn channels(&self) -> ChannelCount {
        STEREO
    }
    fn sample_rate(&self) -> SampleRate {
        HZ
    }
    fn total_duration(&self) -> Option<Duration> {
        None
    }
}

impl Decodable for GameOutput {
    type Decoder = OutputStream;

    fn decoder(&self) -> OutputStream {
        let (mixer, output) = mixer::mixer(STEREO, HZ);
        let _ = self.0.set(mixer);
        OutputStream(output)
    }
}

pub(super) fn install(app: &mut App, mixer: Arc<OnceLock<Mixer>>) {
    app.add_audio_source::<GameOutput>();
    let source = app
        .world_mut()
        .resource_mut::<Assets<GameOutput>>()
        .add(GameOutput(mixer));
    app.world_mut().spawn(AudioPlayer(source));
}

pub(super) struct Clip {
    samples: Box<[i16]>,
    channels: usize,
}

impl Clip {
    #[cfg(test)]
    pub(super) fn silent_frame() -> Arc<Self> {
        Arc::new(Self {
            samples: Box::new([0i16]),
            channels: 1,
        })
    }

    pub(super) fn read(path: &Path) -> Result<Arc<Self>, String> {
        let file = File::open(path).map_err(|e| e.to_string())?;
        let decoder = Decoder::try_from(file).map_err(|e| e.to_string())?;
        let channels = usize::from(decoder.channels().get());
        if decoder.sample_rate() != HZ || !(1..=2).contains(&channels) {
            return Err("expected 48 kHz mono/stereo Ogg".into());
        }
        // Keep long music and ambience in 16-bit PCM only while in use.
        let samples: Box<[i16]> = decoder.map(|s| (s * 32768.0) as i16).collect();
        if samples.len() < channels || !samples.len().is_multiple_of(channels) {
            return Err("incomplete PCM frames".into());
        }
        Ok(Arc::new(Self { samples, channels }))
    }
}

pub(super) type Loaded = (String, Result<Arc<Clip>, String>);

pub(super) fn cue_loader(root: PathBuf) -> (Sender<String>, Receiver<Loaded>) {
    let (jobs, pending) = mpsc::channel::<String>();
    let (finished, ready) = mpsc::channel();
    std::thread::spawn(move || {
        for file in pending {
            let clip = Clip::read(&root.join(&file));
            if finished.send((file, clip)).is_err() {
                break;
            }
        }
    });
    (jobs, ready)
}

#[derive(Default)]
pub(super) struct Level {
    channels: [AtomicU32; 2],
    pub(super) done: AtomicBool,
}

impl Level {
    pub(super) fn set(&self, gain: f32, pan: f32) {
        let pan = pan.clamp(-1., 1.);
        self.channels[0].store((gain * (1. - pan.max(0.)).sqrt()).to_bits(), Relaxed);
        self.channels[1].store((gain * (1. + pan.min(0.)).sqrt()).to_bits(), Relaxed);
    }
}

pub(super) struct Playback {
    clip: Arc<Clip>,
    level: Arc<Level>,
    hz: SampleRate,
    frame: usize,
    right: bool,
    end: usize,
    restart: Option<usize>,
}

impl Playback {
    pub(super) fn new(
        clip: Arc<Clip>,
        level: Arc<Level>,
        pitch: f32,
        looping: bool,
        start: Option<u64>,
        end: Option<u64>,
    ) -> Self {
        let frames = clip.samples.len() / clip.channels;
        let end = if looping {
            end.and_then(|p| usize::try_from(p).ok())
                .filter(|&n| n > 0 && n <= frames)
                .unwrap_or(frames)
        } else {
            frames
        };
        let restart = looping.then(|| {
            start
                .and_then(|p| usize::try_from(p).ok())
                .filter(|&n| n < end)
                .unwrap_or(0)
        });
        let hz =
            SampleRate::new((pitch.clamp(0.25, 4.) * RATE as f32).round() as u32).unwrap_or(HZ);
        Self {
            clip,
            level,
            hz,
            frame: 0,
            right: false,
            end,
            restart,
        }
    }
}

impl Iterator for Playback {
    type Item = f32;
    fn next(&mut self) -> Option<f32> {
        if self.level.done.load(Relaxed) {
            return None;
        }
        if self.frame == self.end {
            self.frame = self.restart?;
        }
        let channel = usize::from(self.right);
        let sample = self.clip.samples
            [self.frame * self.clip.channels + channel.min(self.clip.channels - 1)];
        self.frame += channel;
        self.right = !self.right;
        Some(
            f32::from(sample)
                * (1. / 32768.)
                * f32::from_bits(self.level.channels[channel].load(Relaxed)),
        )
    }
}

impl Drop for Playback {
    fn drop(&mut self) {
        self.level.done.store(true, Relaxed);
    }
}

impl Source for Playback {
    fn current_span_len(&self) -> Option<usize> {
        None
    }
    fn channels(&self) -> ChannelCount {
        STEREO
    }
    fn sample_rate(&self) -> SampleRate {
        self.hz
    }
    fn total_duration(&self) -> Option<Duration> {
        None
    }
}
