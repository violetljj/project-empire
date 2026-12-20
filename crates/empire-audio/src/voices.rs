use std::{
    collections::{BTreeMap, HashMap},
    fs,
    io::ErrorKind,
    path::{Path, PathBuf},
    sync::{
        Arc, OnceLock,
        atomic::Ordering::Relaxed,
        mpsc::{Receiver, Sender},
    },
};

use bevy::prelude::*;
use rodio::mixer::Mixer;
use serde::Deserialize;

#[path = "playback.rs"]
mod playback;
use playback::{Clip, Level, Loaded, Playback};

const MAX_VOICES: usize = 32;

#[derive(Default, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Manifest {
    buses: HashMap<String, f32>,
    category_caps: HashMap<String, usize>,
    events: BTreeMap<String, Event>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Event {
    variants: Vec<String>,
    volume: f32,
    pitch_jitter: f32,
    bus: String,
    #[serde(rename = "loop")]
    looping: bool,
    max_instances: usize,
    cooldown_ms: u32,
    category: String,
    #[serde(skip)]
    samples: Vec<Arc<Clip>>,
    #[serde(skip)]
    next_variant: usize,
    #[serde(skip)]
    next_play: f64,
}

fn settings_path() -> Option<PathBuf> {
    std::env::var_os("EMPIRE_AUDIO_SETTINGS")
        .map(PathBuf::from)
        .or_else(|| {
            Some(
                PathBuf::from(std::env::var_os("LOCALAPPDATA")?)
                    .join("ProjectEmpire/settings.json"),
            )
        })
}

fn volume_settings(path: &Path, buses: &mut HashMap<String, f32>) {
    let text = match fs::read_to_string(path) {
        Ok(text) => text,
        Err(e) if e.kind() == ErrorKind::NotFound => return,
        Err(e) => {
            warn!("audio settings {}: {e}", path.display());
            return;
        }
    };
    match serde_json::from_str::<serde_json::Value>(&text) {
        Ok(value) => {
            let values = value.get("audio").unwrap_or(&value);
            for (bus, gain) in buses {
                if let Some(n) = values.get(bus).and_then(|v| v.as_f64()) {
                    *gain = n.clamp(0., 1.) as f32;
                }
            }
        }
        Err(e) => warn!("audio settings {}: {e}", path.display()),
    }
}

enum CachedCue {
    Loading,
    Missing,
    Ready(Arc<Clip>, f64),
}

struct Voice {
    handle: u64,
    event: String,
    source: Option<u32>,
    touched: bool,
    category: String,
    bus: String,
    gain: f32,
    pan: f32,
    level: Arc<Level>,
}

impl Voice {
    fn foreground(&self) -> bool {
        self.bus == "voice" || self.event.starts_with("order.") || self.category == "alert"
    }
}

impl Drop for Voice {
    fn drop(&mut self) {
        self.level.done.store(true, Relaxed);
    }
}

/// The two independent limits and cooldown apply before picking a variant.
fn fits(category: usize, category_cap: usize, event: usize, event_cap: usize, ready: bool) -> bool {
    ready && category < category_cap && event < event_cap
}

pub(crate) struct Voices {
    manifest: Manifest,
    mixer: Arc<OnceLock<Mixer>>,
    active: Vec<Voice>,
    sequence: u64,
    random: u32,
    now: f64,
    duck: f32,
    pub(crate) settings: empire_client_core::PlayerSettings,
    last_mix: f64,
    loader: Sender<String>,
    loaded: Receiver<Loaded>,
    cues: HashMap<String, CachedCue>,
    pub(crate) peak: usize,
    pub(crate) limited: BTreeMap<String, u64>,
}

impl Voices {
    pub(crate) fn load(root: &Path) -> Self {
        let path = root.join("manifest.json");
        let mut manifest: Manifest = fs::read_to_string(&path)
            .map_err(|e| e.to_string())
            .and_then(|text| serde_json::from_str(&text).map_err(|e| e.to_string()))
            .unwrap_or_else(|e| {
                warn!("audio manifest {}: {e}", path.display());
                Manifest::default()
            });
        if let Some(path) = settings_path() {
            volume_settings(&path, &mut manifest.buses);
        }
        let mut files = HashMap::new();
        for event in manifest.events.values_mut() {
            for file in &event.variants {
                let clip = files.entry(file).or_insert_with(|| {
                    Clip::read(&root.join(file))
                        .inspect_err(|e| warn!("audio file {file}: {e}"))
                        .ok()
                });
                if let Some(clip) = clip {
                    event.samples.push(Arc::clone(clip));
                }
            }
        }
        Self::from_manifest(root, manifest)
    }

    fn from_manifest(root: &Path, manifest: Manifest) -> Self {
        let (loader, loaded) = playback::cue_loader(root.into());
        Self {
            limited: manifest
                .category_caps
                .keys()
                .map(|c| (c.clone(), 0))
                .collect(),
            manifest,
            mixer: Arc::default(),
            active: Vec::with_capacity(MAX_VOICES),
            sequence: 0,
            random: 0x53de_a681,
            now: 0.,
            duck: 1.,
            settings: empire_client_core::PlayerSettings::default(),
            last_mix: 0.,
            loader,
            loaded,
            cues: HashMap::new(),
            peak: 0,
        }
    }

    pub(crate) fn install_output(&self, app: &mut App) {
        playback::install(app, self.mixer.clone());
    }
    pub(crate) fn output_ready(&self) -> bool {
        self.mixer.get().is_some()
    }
    pub(crate) fn active_count(&self) -> usize {
        self.active.len()
    }
    pub(crate) fn event_ids(&self) -> impl Iterator<Item = &str> {
        self.manifest.events.keys().map(String::as_str)
    }

    pub(crate) fn reset(&mut self) {
        self.active.clear();
        for event in self.manifest.events.values_mut() {
            event.next_play = 0.;
            event.next_variant = 0;
        }
        self.duck = 1.;
    }

    pub(crate) fn begin(&mut self, now: f64) {
        self.now = now;
        self.active.retain_mut(|v| {
            v.touched = false;
            !v.level.done.load(Relaxed)
        });
        for (file, result) in self.loaded.try_iter() {
            let status = match result {
                Ok(clip) => CachedCue::Ready(clip, now),
                Err(e) => {
                    warn!("audio file {file}: {e}");
                    CachedCue::Missing
                }
            };
            self.cues.insert(file, status);
        }
        self.cues.retain(|_, cue| match cue {
            CachedCue::Ready(clip, loaded) => Arc::strong_count(clip) > 1 || now - *loaded < 8.,
            _ => true,
        });
    }

    pub(crate) fn shot(&mut self, id: &str, gain: f32, pan: f32) {
        self.effect(id, None, gain, pan);
    }

    pub(crate) fn effect_loop(&mut self, id: &str, source: u32, gain: f32, pan: f32) {
        if gain <= 0. {
            return;
        }
        if let Some(v) = self
            .active
            .iter_mut()
            .find(|v| v.source == Some(source) && v.event == id)
        {
            v.gain = gain * self.manifest.events[id].volume;
            v.pan = pan;
            v.touched = true;
        } else {
            self.effect(id, Some(source), gain, pan);
        }
    }

    fn effect(&mut self, id: &str, source: Option<u32>, gain: f32, pan: f32) {
        let Some(event) = self.manifest.events.get(id) else {
            return;
        };
        if gain <= 0. || event.samples.is_empty() || !self.output_ready() {
            return;
        }
        let category = &event.category;
        let cap = self
            .manifest
            .category_caps
            .get(category)
            .copied()
            .unwrap_or(0);
        let count = self
            .active
            .iter()
            .filter(|v| v.category == *category)
            .count();
        let same = self.active.iter().filter(|v| v.event == id).count();
        if !fits(
            count,
            cap,
            same,
            event.max_instances,
            self.now >= event.next_play,
        ) {
            *self.limited.entry(category.clone()).or_default() += 1;
            return;
        }
        if self.active.len() == MAX_VOICES {
            let victim = (category == "alert")
                .then(|| {
                    self.active
                        .iter()
                        .position(|v| matches!(v.category.as_str(), "work" | "combat" | "city"))
                })
                .flatten();
            if let Some(index) = victim {
                self.active.swap_remove(index);
            } else {
                *self.limited.entry(category.clone()).or_default() += 1;
                return;
            }
        }
        let event = self
            .manifest
            .events
            .get_mut(id)
            .expect("just selected this event");
        let clip = event.samples[event.next_variant].clone();
        event.next_variant = (event.next_variant + 1) % event.samples.len();
        event.next_play = self.now + f64::from(event.cooldown_ms) / 1000.;
        // Independent of sim RNG and replay state.
        self.random ^= self.random << 13;
        self.random ^= self.random >> 17;
        self.random ^= self.random << 5;
        let pitch = 1. + (self.random as f32 / u32::MAX as f32 * 2. - 1.) * event.pitch_jitter;
        let level = Arc::new(Level::default());
        let sound = Playback::new(clip, level.clone(), pitch, event.looping, None, None);
        let voice = Voice {
            handle: self.sequence,
            event: id.to_owned(),
            source,
            touched: true,
            category: event.category.clone(),
            bus: event.bus.clone(),
            gain: gain * event.volume,
            pan,
            level,
        };
        self.play(voice, sound);
    }

    fn play(&mut self, voice: Voice, sound: Playback) {
        if let Some(mixer) = self.mixer.get() {
            voice.level.set(self.gain(&voice), voice.pan);
            trace!(target: "empire_audio::playback", event = %voice.event, bus = %voice.bus, "voice started");
            mixer.add(sound);
            self.active.push(voice);
            self.sequence += 1;
            self.peak = self.peak.max(self.active.len());
        }
    }

    fn gain(&self, v: &Voice) -> f32 {
        let buses = &self.manifest.buses;
        // CueDeck owns the score envelope. Alerts only suppress background effects here.
        let duck = if v.bus == "music" || v.foreground() {
            1.
        } else {
            self.duck
        };
        v.gain
            * duck
            * buses.get("master").copied().unwrap_or(1.)
            * buses.get(&v.bus).copied().unwrap_or(1.)
            * self.settings.gain(&v.bus)
    }

    pub(crate) fn foreground_active(&self) -> bool {
        self.active
            .iter()
            .any(|v| v.foreground() && self.gain(v) > 0.)
    }

    pub(crate) fn prepare_cue(&mut self, file: &str) {
        if !self.cues.contains_key(file) && self.loader.send(file.to_owned()).is_ok() {
            self.cues.insert(file.to_owned(), CachedCue::Loading);
        }
    }

    pub(crate) fn start_cue(
        &mut self,
        file: &str,
        ambience: bool,
        looping: bool,
        loop_start: Option<u64>,
        loop_end: Option<u64>,
        gain: f32,
    ) -> Option<u64> {
        if !self.output_ready() {
            return None;
        }
        self.prepare_cue(file);
        let Some(CachedCue::Ready(clip, _)) = self.cues.get(file) else {
            return None;
        };
        let bus = if ambience { "ambience" } else { "music" };
        let count = self.active.iter().filter(|v| v.category == bus).count();
        if self.active.len() >= MAX_VOICES
            || count >= self.manifest.category_caps.get(bus).copied().unwrap_or(0)
        {
            *self.limited.entry(bus.into()).or_default() += 1;
            return None;
        }
        let handle = self.sequence;
        let level = Arc::new(Level::default());
        let sound = Playback::new(
            clip.clone(),
            level.clone(),
            1.,
            looping,
            loop_start,
            loop_end,
        );
        self.play(
            Voice {
                handle,
                source: None,
                event: file.into(),
                touched: true,
                category: bus.into(),
                bus: bus.into(),
                gain,
                pan: 0.,
                level,
            },
            sound,
        );
        Some(handle)
    }

    pub(crate) fn cue_alive(&self, handle: u64) -> bool {
        self.active
            .iter()
            .any(|v| v.handle == handle && !v.level.done.load(Relaxed))
    }
    pub(crate) fn cue_gain(&mut self, handle: u64, gain: f32) {
        if let Some(v) = self.active.iter_mut().find(|v| v.handle == handle) {
            v.gain = gain;
        }
    }
    pub(crate) fn stop_cue(&mut self, handle: u64) {
        if let Some(i) = self.active.iter().position(|v| v.handle == handle) {
            self.active.swap_remove(i);
        }
    }

    pub(crate) fn end(&mut self) {
        self.active.retain(|v| v.source.is_none() || v.touched);
        let alarm = self
            .active
            .iter()
            .any(|v| v.category == "alert" && self.gain(v) > 0.);
        let (target, seconds) = if alarm { (0.4, 0.035) } else { (1.0, 0.45) };
        let dt = (self.now - self.last_mix).max(0.) as f32;
        self.last_mix = self.now;
        self.duck += (target - self.duck) * (1. - (-dt / seconds).exp());
        for v in &self.active {
            v.level.set(self.gain(v), v.pan);
        }
    }
}

#[cfg(test)]
mod tests;
