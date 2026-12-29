//! TASK-254 score and soundscape. All gains below are before the user's bus mix.
use std::{
    collections::BTreeSet,
    fs::{self, File},
    io::{self, Read, Seek, SeekFrom},
    path::Path,
};

use bevy::log::warn;
use empire_contracts::generated::ArchStyleId;
use empire_host::runner::WorldView;
use serde::Deserialize;

use crate::voices::Voices;

const FADE: f32 = 4.0;

/// Sine and its time reverse have constant summed power. Two unrelated
/// orchestra recordings should not lose 3 dB halfway through a hand-off.
fn handoff(seconds: f32) -> f32 {
    ((seconds / FADE).clamp(0.0, 1.0) * std::f32::consts::FRAC_PI_2).sin()
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum Mood {
    Menu,
    Peace,
    Tension,
    Battle,
    Recovery,
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum Accent {
    AgeUp,
    Victory,
    Defeat,
}

/// The local civilization's music group: its architecture style's own id, so a library added for it
/// (TASK-285) plays without code changes.
pub(crate) fn cue_civ(view: &WorldView) -> &'static str {
    match view.local_civilization.as_ref().map(|c| c.arch_style) {
        Some(ArchStyleId::WestEurope) => "west_europe",
        Some(ArchStyleId::SteppeNomad) => "steppe_nomad",
        Some(ArchStyleId::EastAsia) => "east_asia",
        Some(ArchStyleId::DesertOasis) => "desert_oasis",
        Some(ArchStyleId::NordicViking) => "nordic_viking",
        Some(ArchStyleId::ByzantineMed) => "byzantine_med",
        Some(ArchStyleId::MesoSun) => "meso_sun",
        Some(ArchStyleId::IronforgeGuild) => "ironforge_guild",
        _ => "shared",
    }
}

/// A style with no tracks of its own for a state borrows the closest library that has them, so no
/// civilization plays a silent match.
fn kin(civ: &str) -> &'static str {
    match civ {
        "steppe_nomad" | "desert_oasis" => "steppe_nomad",
        _ => "west_europe",
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Cue {
    id: String,
    file: String,
    state: String,
    civ: String,
    #[serde(rename = "loop")]
    looping: bool,
    loop_start_sample: Option<u64>,
    loop_end_sample: Option<u64>,
    #[serde(skip)]
    duration: f32,
    #[serde(skip)]
    last_play: u64,
}

#[derive(Deserialize)]
struct Sheet {
    cues: Vec<Cue>,
}

// The last complete Vorbis EOS page gives the per-channel PCM frame count.
// One bounded read per track at startup, with no PCM decoding on the game thread.
fn duration(path: &Path) -> io::Result<f32> {
    let mut file = File::open(path)?;
    let tail_len = file.metadata()?.len().min(65_307);
    file.seek(SeekFrom::End(-(tail_len as i64)))?;
    let mut tail = Vec::with_capacity(tail_len as usize);
    file.read_to_end(&mut tail)?;
    for i in (0..tail.len().saturating_sub(26)).rev() {
        let page = &tail[i..];
        if !page.starts_with(b"OggS\0") || page[5] & 4 == 0 {
            continue;
        }
        let segments = usize::from(page[26]);
        let Some(table) = page.get(27..27 + segments) else {
            continue;
        };
        let size = 27 + segments + table.iter().map(|&n| usize::from(n)).sum::<usize>();
        if size == page.len() {
            let frames = u64::from_le_bytes(page[6..14].try_into().expect("complete page header"));
            return Ok(frames as f32 / 48_000.0);
        }
    }
    Err(io::Error::new(
        io::ErrorKind::InvalidData,
        "missing Vorbis end page",
    ))
}

#[derive(Clone, Copy)]
struct Play {
    clip: usize,
    handle: u64,
    age: f32,
    looping: bool,
}

#[derive(Default)]
pub(crate) struct CueDeck {
    clips: Vec<Cue>,
    clock: u64,
    song: Option<Play>,
    // Handle, volume at release, seconds remaining.
    release: Option<(u64, f32, f32)>,
    stinger: Option<Play>,
    pending: Option<Accent>,
    ending: bool,
    battle_hold: f32,
    tension_hold: f32,
    music_duck: f32,
    focus: f32,
    focus_hold: f32,
    ambience: [Option<Play>; 4],
    town_pan: f32,
    weights: [f32; 4],
    has_ambience: bool,
}

impl CueDeck {
    pub(crate) fn load(audio_root: &Path) -> Self {
        let path = audio_root.join("music/cues.json");
        let mut deck = Self {
            music_duck: 1.0,
            ..Self::default()
        };
        let sheet = fs::read(&path)
            .and_then(|bytes| serde_json::from_slice::<Sheet>(&bytes).map_err(io::Error::other));
        let sheet = match sheet {
            Ok(sheet) => sheet,
            Err(error) => {
                warn!("audio: {} unavailable ({error})", path.display());
                return deck;
            }
        };
        let mut warned = BTreeSet::new();
        for mut cue in sheet.cues {
            match duration(&audio_root.join(&cue.file)) {
                Ok(seconds) if seconds > 0.0 => cue.duration = seconds,
                result => {
                    if warned.insert(cue.file.clone()) {
                        warn!("audio: skipping {} ({result:?})", cue.file);
                    }
                    continue;
                }
            }
            deck.has_ambience |= cue.state == "ambience";
            deck.clips.push(cue);
        }
        deck
    }

    pub(crate) fn has_ambience(&self) -> bool {
        self.has_ambience
    }

    /// A new host session owns a fresh mix. The caller clears its live voices too.
    pub(crate) fn reset(&mut self) {
        // Carry only least-recently-heard ranks over into a rematch. Never
        // resume the old song, voice handles, cooldowns or fight state.
        *self = Self {
            clips: std::mem::take(&mut self.clips),
            clock: self.clock,
            has_ambience: self.has_ambience,
            music_duck: 1.0,
            ..Self::default()
        };
    }

    // Prefer tracks for the current architecture; the shared group is the fallback.
    // Oldest-played selection visits every variant before cycling.
    fn pick(&self, civ: &str, state: &str, biome: Option<usize>) -> Option<(usize, usize)> {
        let matches =
            |c: &Cue| c.state == state && biome.is_none_or(|b| biome_of(&c.id) == Some(b));
        let selected_civ = [civ, "shared", kin(civ)]
            .into_iter()
            .find(|group| self.clips.iter().any(|c| c.civ == *group && matches(c)))
            .unwrap_or("shared");
        let choices = self
            .clips
            .iter()
            .enumerate()
            .filter(|(_, c)| c.civ == selected_civ && matches(c));
        let count = choices.clone().count();
        choices
            .min_by_key(|(_, c)| c.last_play)
            .map(|(index, _)| (index, count))
    }

    fn start(
        &mut self,
        voices: &mut Voices,
        index: usize,
        looping: bool,
        gain: f32,
    ) -> Option<Play> {
        let cue = &mut self.clips[index];
        let handle = voices.start_cue(
            &cue.file,
            cue.state == "ambience",
            looping,
            cue.loop_start_sample,
            cue.loop_end_sample,
            gain,
        )?;
        self.clock += 1;
        cue.last_play = self.clock;
        Some(Play {
            clip: index,
            handle,
            age: 0.0,
            looping,
        })
    }

    fn release_song(&mut self, voices: &mut Voices) {
        if let Some(song) = self.song.take() {
            if let Some((old, _, _)) = self.release.take() {
                voices.stop_cue(old);
            }
            self.release = Some((song.handle, handoff(song.age), FADE));
        }
    }

    // One envelope for both halves of a crossfade. Bridge short gaps in rapid orders,
    // and let an age-up stinger take priority instead of multiplying two reductions.
    fn score_gain(&mut self, dt: f32, foreground: bool) -> f32 {
        const FOCUSED: f32 = 0.630_957_37; // -4 dB
        if foreground {
            self.focus_hold = 0.08;
            self.focus = (self.focus + dt / 0.10).min(1.);
        } else {
            let release = (dt - self.focus_hold).max(0.);
            self.focus_hold = (self.focus_hold - dt).max(0.);
            self.focus = (self.focus - release / 0.55).max(0.);
        }
        self.music_duck.min(1. - self.focus * (1. - FOCUSED))
    }

    fn score(&mut self, voices: &mut Voices, dt: f32, civ: &str, state: &str) {
        let gain = self.score_gain(dt, voices.foreground_active());
        if let Some((handle, start_gain, remaining)) = &mut self.release {
            *remaining -= dt;
            if *remaining <= 0.0 || !voices.cue_alive(*handle) {
                voices.stop_cue(*handle);
                self.release = None;
            } else {
                voices.cue_gain(*handle, *start_gain * handoff(*remaining) * gain);
            }
        }
        if let Some(song) = &mut self.song {
            song.age += dt;
            if voices.cue_alive(song.handle) {
                voices.cue_gain(song.handle, handoff(song.age) * gain);
            } else {
                self.song = None;
            }
        }
        if self.ending {
            self.release_song(voices);
            return;
        }
        let Some((index, count)) = self.pick(civ, state, None) else {
            self.release_song(voices);
            return;
        };
        if let Some(song) = self.song {
            let clip = &self.clips[song.clip];
            let end = clip
                .loop_end_sample
                .map_or(clip.duration, |v| v as f32 / 48_000.0);
            if clip.state == state && clip.civ == self.clips[index].civ {
                if song.looping || count == 1 {
                    return;
                }
                let transition_at = end - FADE.min(end * 0.5);
                // Decode ahead so the outgoing track has four full seconds left when the next starts.
                if song.age >= transition_at - 5.0 {
                    voices.prepare_cue(&self.clips[index].file);
                }
                if song.age < transition_at {
                    return;
                }
            }
        }
        let looping = count == 1 && self.clips[index].looping;
        if let Some(next) = self.start(voices, index, looping, 0.0) {
            self.release_song(voices);
            self.song = Some(next);
        }
    }

    fn accent(&mut self, voices: &mut Voices, dt: f32, civ: &str, accent: Option<Accent>) {
        if let Some(kind) = accent.filter(|_| !self.ending) {
            if let Some(previous) = self.stinger.take() {
                voices.stop_cue(previous.handle);
            }
            self.ending = kind != Accent::AgeUp;
            self.pending = Some(kind);
        }
        if let Some(kind) = self.pending {
            let state = match kind {
                Accent::AgeUp => "age_up",
                Accent::Victory => "victory",
                Accent::Defeat => "defeat",
            };
            if let Some((index, _)) = self.pick(civ, state, None) {
                if let Some(play) =
                    self.start(voices, index, false, if self.ending { 0.0 } else { 1.0 })
                {
                    self.stinger = Some(play);
                    self.pending = None;
                }
            } else {
                self.pending = None;
            }
        }
        if let Some(play) = &mut self.stinger {
            play.age += dt;
            if !voices.cue_alive(play.handle) {
                self.stinger = None;
            } else if self.ending {
                voices.cue_gain(play.handle, handoff(play.age));
            }
        }
        let target = if self.stinger.is_some() && !self.ending {
            0.25
        } else {
            1.0
        };
        let response = if target < self.music_duck { 8.0 } else { 2.0 };
        self.music_duck += (target - self.music_duck) * (1.0 - (-dt * response).exp());
    }

    fn ambience(
        &mut self,
        voices: &mut Voices,
        dt: f32,
        civ: &str,
        terrain: crate::terrain::Landscape,
    ) {
        // The quiet first phrase of the result can otherwise disappear
        // beneath wind and water. Use the terrain's existing 1.2 s envelope
        // on both edges, never the attack-warning compressor or a hard cut.
        let bed = self
            .stinger
            .filter(|_| self.ending)
            .map_or(1., |play| voices.ending_bed(play.handle));
        for (b, target) in terrain.weights.into_iter().enumerate() {
            let fade = if b == 3 && target < self.weights[b] {
                0.42
            } else {
                1.2
            };
            self.weights[b] += (target * bed - self.weights[b]) * (1.0 - (-dt / fade).exp());
            let gain = self.weights[b];
            if let Some(play) = self.ambience[b] {
                if gain < 0.002 || !voices.cue_alive(play.handle) {
                    voices.stop_cue(play.handle);
                    self.ambience[b] = None;
                } else {
                    voices.cue_gain(play.handle, gain);
                }
            }
            if gain >= 0.004
                && self.ambience[b].is_none()
                && let Some((index, count)) = self.pick(civ, "ambience", Some(b))
            {
                self.ambience[b] =
                    self.start(voices, index, count == 1 && self.clips[index].looping, gain);
            }
        }
        self.town_pan += (terrain.town_pan - self.town_pan) * (1. - (-dt / 0.36).exp());
        if let Some(play) = self.ambience[3] {
            voices.cue_pan(play.handle, self.town_pan);
        }
    }

    pub(crate) fn update(
        &mut self,
        voices: &mut Voices,
        dt: f32,
        civ: &str,
        mood: Mood,
        accent: Option<Accent>,
        terrain: crate::terrain::Landscape,
    ) {
        if self.clips.is_empty() {
            return;
        }
        if mood == Mood::Menu {
            self.ending = false;
            self.pending = None;
            if let Some(stinger) = self.stinger.take() {
                voices.stop_cue(stinger.handle);
            }
            self.battle_hold = 0.0;
            self.tension_hold = 0.0;
        }
        // Hold the score between volleys and let battle cool through tension.
        self.battle_hold = if mood == Mood::Battle {
            8.0
        } else {
            let remaining = (self.battle_hold - dt).max(0.0);
            if mood == Mood::Recovery {
                remaining.min(2.5)
            } else {
                remaining
            }
        };
        self.tension_hold = if matches!(mood, Mood::Battle | Mood::Tension | Mood::Recovery) {
            16.0
        } else {
            (self.tension_hold - dt).max(0.0)
        };
        let state = if mood == Mood::Menu {
            "menu"
        } else if self.battle_hold > 0.0 {
            "battle"
        } else if self.tension_hold > 0.0 {
            "tension"
        } else {
            "peace"
        };
        self.accent(voices, dt, civ, accent);
        self.score(voices, dt, civ, state);
        if self.has_ambience {
            self.ambience(voices, dt, civ, terrain);
        }
    }
}

#[test]
fn unrelated_song_crossfades_keep_power_and_a_rematch_rotates_its_opening() {
    for i in 0..=40 {
        let age = i as f32 / 10.;
        let power = handoff(age).powi(2) + handoff(FADE - age).powi(2);
        assert!((power - 1.0).abs() < 0.00001);
    }
    let cue = |id: &str| Cue {
        id: id.into(),
        file: format!("{id}.ogg"),
        state: "peace".into(),
        civ: "west_europe".into(),
        looping: true,
        loop_start_sample: None,
        loop_end_sample: None,
        duration: 180.0,
        last_play: 0,
    };
    let mut deck = CueDeck {
        clips: vec![cue("first"), cue("other")],
        ..Default::default()
    };
    assert_eq!(deck.pick("west_europe", "peace", None), Some((0, 2)));
    deck.clock = 1;
    deck.clips[0].last_play = 1;
    deck.battle_hold = 8.0;
    deck.ending = true;
    deck.reset();
    assert_eq!(deck.pick("west_europe", "peace", None), Some((1, 2)));
    assert_eq!(deck.clock, 1);
    assert_eq!(deck.battle_hold, 0.);
    assert!(!deck.ending);
}

#[test]
fn orders_share_a_single_music_dip_and_leave_stingers_in_charge() {
    let mut deck = CueDeck::default();
    deck.reset();
    let attack = deck.score_gain(0.05, true);
    let low = deck.score_gain(0.05, true);
    assert!(low < attack && attack < 1.);
    assert!((20. * low.log10() + 4.).abs() < 0.001);
    assert_eq!(deck.score_gain(0.06, false), low);
    assert_eq!(deck.score_gain(0.10, true), low);
    let rising = deck.score_gain(0.3, false);
    assert!(low < rising && rising < 1.);
    assert_eq!(deck.score_gain(0.34, false), 1.);
    deck.music_duck = 0.25;
    assert_eq!(deck.score_gain(0.2, true), 0.25);
    deck.reset();
    assert_eq!(deck.score_gain(0., false), 1.);
}

fn biome_of(id: &str) -> Option<usize> {
    match id.strip_prefix("ambience.")?.split('.').next()? {
        "forest" => Some(0),
        "water" | "river" => Some(1),
        "grassland" | "grass" | "steppe" => Some(2),
        "town" => Some(3),
        _ => None,
    }
}
