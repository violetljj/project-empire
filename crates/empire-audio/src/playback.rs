//! PCM voices at 48 kHz, routed through a single reconnectable output.
use std::{
    fs::File,
    path::{Path, PathBuf},
    sync::{
        Arc,
        atomic::{AtomicBool, AtomicU32, Ordering::Relaxed},
        mpsc::{self, Receiver, Sender},
    },
    time::Duration,
};

use rodio::{ChannelCount, Decoder, SampleRate, Source, mixer::MixerSource};

#[path = "playback/capture.rs"]
mod capture;
#[path = "playback/device.rs"]
pub(super) mod device;
#[path = "playback/field.rs"]
pub(super) mod field;
#[path = "playback/pages.rs"]
mod pages;

const RATE: u32 = 48_000;
const HZ: SampleRate = SampleRate::new(RATE).expect("nonzero sample rate");
const STEREO: ChannelCount = ChannelCount::new(2).expect("stereo");

/// Progress means the device is reading, even in a silent lobby.
struct OutputStream {
    receive: MixerSource,
    capture: Option<capture::Tap>,
    pulse: Arc<device::Pulse>,
    samples: u16,
}

impl Iterator for OutputStream {
    type Item = f32;
    fn next(&mut self) -> Option<f32> {
        self.samples += 1;
        if self.samples == 2048 {
            self.samples = 0;
            self.pulse.advanced.store(true, Relaxed);
        }
        let sample = self.receive.next().unwrap_or(0.);
        if let Some(tap) = self.capture.as_mut()
            && !tap.sample(sample)
        {
            self.capture = None;
        }
        Some(sample)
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

pub(super) struct Clip {
    samples: Box<[i16]>,
    channels: usize,
    tail: Option<Box<pages::Track>>,
}

/// A falling fifth below the bright plucked attack alarm. A short breath
/// followed by a longer one; partials darken as the lip releases. Render
/// once when loading the bank, not on the device thread or per notification.
pub(super) fn rally_call() -> Arc<Clip> {
    use std::f32::consts::{PI, TAU};
    fn note(t: f32, hz: f32, length: f32) -> f32 {
        if !(0.0..length).contains(&t) {
            return 0.;
        }
        let phase = t / length;
        let gate = (t / 0.026).min(1.) * ((length - t) / 0.115).min(1.);
        let lip = gate * (0.79 + 0.18 * (PI * phase).sin());
        let p = TAU
            * hz
            * (t + 0.00106 * (-74. * t).exp() - 0.00022 * (31. * t).cos() - 0.0008 * phase.powi(5));
        let brass = p.sin() * 0.78
            + lip
                * (0.68 * (2. * p + 0.07).sin()
                    + 0.49 * (3. * p - 0.41).sin()
                    + 0.33 * (4. * p + 0.35).sin()
                    + 0.14 * (5. * p - 0.11).sin()
                    + 0.08 * (7. * p + 0.35).sin());
        let air = 0.059 * (7.28 * p + 1.02 * (11. * p).sin()).sin() * (1. - 0.58 * lip);
        lip * (brass * 0.28 + air)
    }
    let mut pcm: Vec<f32> = (0..RATE * 570 / 1000)
        .map(|i| {
            let t = i as f32 / RATE as f32;
            note(t, 294., 0.201) + note(t - 0.205, 196., 0.298)
        })
        .collect();
    let delay = (RATE * 45 / 1000) as usize;
    for i in (delay..pcm.len()).rev() {
        let reflection = 0.18 * pcm[i - delay];
        pcm[i] += reflection;
    }
    let samples = pcm.into_iter().map(|s| (s * 32767.) as i16).collect();
    Arc::new(Clip {
        samples,
        channels: 1,
        tail: None,
    })
}

#[test]
fn rally_signal_is_short_with_a_clean_release_and_headroom() {
    let call = rally_call();
    assert_eq!(call.samples.len(), 27360);
    assert_eq!(call.channels, 1);
    assert_eq!(call.samples[0], 0);
    assert_eq!(call.samples.last(), Some(&0));
    let peak = call.samples.iter().map(|x| x.unsigned_abs()).max().unwrap();
    assert!((12000..20000).contains(&peak));
}

impl Clip {
    #[cfg(test)]
    pub(super) fn silent_frame() -> Arc<Self> {
        Arc::new(Self {
            samples: Box::new([0i16]),
            channels: 1,
            tail: None,
        })
    }

    pub(super) fn read(path: &Path) -> Result<Arc<Self>, String> {
        let file = File::open(path).map_err(|e| e.to_string())?;
        let decoder = Decoder::try_from(file).map_err(|e| e.to_string())?;
        let channels = usize::from(decoder.channels().get());
        if decoder.sample_rate() != HZ || !(1..=2).contains(&channels) {
            return Err("expected 48 kHz mono/stereo Ogg".into());
        }
        // Short effects can be triggered many times at different pitches.
        let samples: Box<[i16]> = decoder.map(|s| (s * 32768.0) as i16).collect();
        if samples.len() < channels || !samples.len().is_multiple_of(channels) {
            return Err("incomplete PCM frames".into());
        }
        Ok(Arc::new(Self {
            samples,
            channels,
            tail: None,
        }))
    }
}

pub(super) type Loaded = (String, Result<Arc<Clip>, String>);

pub(super) fn cue_loader(root: PathBuf) -> (Sender<String>, Receiver<Loaded>) {
    let (jobs, pending) = mpsc::channel::<String>();
    let (finished, ready) = mpsc::channel();
    std::thread::spawn(move || {
        for file in pending {
            let clip = pages::load(&root.join(&file));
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
    pub(super) starved: AtomicU32,
}

impl Level {
    pub(super) fn set(&self, gain: f32, pan: f32) {
        // A quarter of the viewport used to give only 1.25 dB of separation,
        // easily masked by the stereo score. Keep centre gain (including UI
        // and the score) unchanged, and total power constant for mono sources.
        // The soft knee leaves some sound in the far ear, even at the edge.
        let x = pan.clamp(-1., 1.);
        let side = x / (x * x + 0.16).sqrt();
        self.channels[0].store((gain * (1. - side).sqrt()).to_bits(), Relaxed);
        self.channels[1].store((gain * (1. + side).sqrt()).to_bits(), Relaxed);
    }
}

#[test]
fn camera_pan_preserves_centre_and_power_and_separates_nearby_sources() {
    let level = Level::default();
    let channels = |x| {
        level.set(0.5, x);
        level
            .channels
            .each_ref()
            .map(|c| f32::from_bits(c.load(Relaxed)))
    };
    assert_eq!(channels(0.), [0.5; 2]);
    let mut previous = 0.5;
    for tick in 1..=10 {
        let x = tick as f32 / 10.;
        let [l, r] = channels(x);
        assert_eq!([r, l], channels(-x));
        assert!(l > 0. && r > previous);
        assert!((l * l + r * r - 0.5).abs() < 1e-6);
        previous = r;
    }
    let [l, r] = channels(0.25);
    assert!(r > l * 1.7);
}

pub(super) struct Playback {
    clip: Arc<Clip>,
    level: Arc<Level>,
    hz: SampleRate,
    frame: usize,
    right: bool,
    end: usize,
    restart: Option<usize>,
    supply: Option<pages::Supply>,
    width: f32,
    air: f32,
    memory: [f32; 2],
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
            supply: None,
            width: 1.,
            air: 1.,
            memory: [0.; 2],
        }
    }

    // Short positional effects only. Farther transients lose their brittle
    // edge first. Neither score pages, alarms nor moving loops are filtered.
    pub(super) fn stage(&mut self, gain: f32, width: f32) {
        self.width = width.clamp(0., 1.);
        self.air = 0.24 + 0.76 * gain.clamp(0., 1.).sqrt();
    }

    pub(super) fn cue(
        clip: Arc<Clip>,
        level: Arc<Level>,
        looping: bool,
        start: Option<u64>,
        end: Option<u64>,
    ) -> std::io::Result<Self> {
        let mut voice = Self::new(clip, level, 1., looping, start, end);
        voice.supply = pages::open(&voice.clip, &voice.level, looping, start, end)?;
        Ok(voice)
    }
}

impl Iterator for Playback {
    type Item = f32;
    fn next(&mut self) -> Option<f32> {
        if self.level.done.load(Relaxed) {
            return None;
        }
        if self.frame == self.end {
            if let Some(pages) = &mut self.supply {
                match pages.advance(&self.level) {
                    Some(0) => return Some(0.),
                    Some(samples) => {
                        self.frame = 0;
                        self.end = samples / self.clip.channels;
                    }
                    None => return None,
                }
            } else {
                self.frame = self.restart?;
            }
        }
        let channel = usize::from(self.right);
        let data = self
            .supply
            .as_ref()
            .and_then(pages::Supply::current)
            .unwrap_or(&self.clip.samples);
        let base = self.frame * self.clip.channels;
        let mut sample = f32::from(data[base + channel.min(self.clip.channels - 1)]);
        if self.width < 1. && self.clip.channels == 2 {
            let other = f32::from(data[base + 1 - channel]);
            sample += (other - sample) * 0.5 * (1. - self.width);
        }
        if self.air < 1. {
            self.memory[channel] += self.air * (sample - self.memory[channel]);
            sample = self.memory[channel];
        }
        self.frame += channel;
        self.right = !self.right;
        Some(sample * (1. / 32768.) * f32::from_bits(self.level.channels[channel].load(Relaxed)))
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
