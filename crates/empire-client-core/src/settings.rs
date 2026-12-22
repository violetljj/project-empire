//! Persist only local presentation and input preferences; none are part of a command or save.
use std::path::PathBuf;

use bevy::prelude::Resource;
use serde_json::{Value, json};

const BINDINGS: [(&str, &str); 9] = [
    ("focus_selection", "Space"),
    ("focus_town", "KeyH"),
    ("return_camera", "Backspace"),
    ("jump_to_attack", "F3"),
    ("zoom_in", "PageUp"),
    ("zoom_out", "PageDown"),
    ("stop", "KeyS"),
    ("patrol", "KeyJ"),
    ("pause", "KeyP"),
];
const FREE: [&str; 15] = [
    "KeyI",
    "KeyK",
    "KeyL",
    "KeyM",
    "KeyN",
    "KeyO",
    "KeyY",
    "F2",
    "F7",
    "Home",
    "End",
    "Semicolon",
    "Quote",
    "Minus",
    "Equal",
];
const LIMITS: [u16; 5] = [0, 30, 60, 90, 120];

#[derive(Resource, Clone, Copy, PartialEq, Debug)]
pub struct PlayerSettings {
    pub master: f32,
    pub music: f32,
    /// Preserve older settings: this controls *all* non-music sounds, before the four trims.
    pub effects: f32,
    pub sfx: f32,
    pub ui: f32,
    pub voice: f32,
    pub ambience: f32,
    pub fullscreen: bool,
    pub hud_scale: u16,
    pub camera_speed: u16,
    pub edge_pan: bool,
    pub reduced_effects: bool,
    pub high_contrast: bool,
    pub brief_alerts: bool,
    pub frame_limit: u16,
    pub power_saver: bool,
    keys: [&'static str; BINDINGS.len()],
}

impl Default for PlayerSettings {
    fn default() -> Self {
        Self {
            master: 1.0,
            music: 1.0,
            effects: 1.0,
            sfx: 1.0,
            ui: 1.0,
            voice: 1.0,
            ambience: 1.0,
            fullscreen: false,
            hud_scale: 100,
            camera_speed: 100,
            edge_pan: true,
            reduced_effects: false,
            high_contrast: false,
            brief_alerts: false,
            frame_limit: 0,
            power_saver: false,
            keys: BINDINGS.map(|(_, code)| code),
        }
    }
}

impl PlayerSettings {
    pub fn saved() -> Self {
        file()
            .and_then(|path| std::fs::read_to_string(path).ok())
            .and_then(|text| serde_json::from_str::<Value>(&text).ok())
            .map_or_else(Self::default, |value| Self::default().merged(&value))
    }

    pub fn shortcuts(&self) -> impl Iterator<Item = (&'static str, &'static str)> {
        BINDINGS.into_iter().map(|(name, _)| name).zip(self.keys)
    }

    pub fn merged(self, value: &Value) -> Self {
        let level = |key: &str, old: f32| value[key].as_f64().map_or(old, |v| v as f32);
        let flag = |key: &str, old| value[key].as_bool().unwrap_or(old);
        let number = |key: &str, old| {
            value[key]
                .as_u64()
                .and_then(|v| u16::try_from(v).ok())
                .unwrap_or(old)
        };
        let mut keys = self.keys;
        // An override may use its original key or one unreserved key. Validate
        // the entire resulting chord table before replacing even a single key.
        if let Some(change) = value["shortcuts"].as_object() {
            for (index, (name, default)) in BINDINGS.into_iter().enumerate() {
                if let Some(code) = change.get(name).and_then(Value::as_str)
                    && let Some(key) = FREE.into_iter().chain([default]).find(|key| *key == code)
                {
                    keys[index] = key;
                }
            }
            if keys
                .iter()
                .enumerate()
                .any(|(index, code)| keys[..index].contains(code))
            {
                keys = self.keys;
            }
        }
        let limit = number("frameLimit", self.frame_limit);
        Self {
            master: level("master", self.master),
            music: level("music", self.music),
            effects: level("effects", self.effects),
            sfx: level("sfx", self.sfx),
            ui: level("ui", self.ui),
            voice: level("voice", self.voice),
            ambience: level("ambience", self.ambience),
            fullscreen: flag("fullscreen", self.fullscreen),
            hud_scale: number("hudScale", self.hud_scale).clamp(80, 140),
            camera_speed: number("cameraSpeed", self.camera_speed).clamp(50, 200),
            edge_pan: flag("edgePan", self.edge_pan),
            reduced_effects: flag("reducedEffects", self.reduced_effects),
            high_contrast: flag("highContrast", self.high_contrast),
            brief_alerts: flag("briefAlerts", self.brief_alerts),
            frame_limit: if LIMITS.contains(&limit) {
                limit
            } else {
                self.frame_limit
            },
            power_saver: flag("powerSaver", self.power_saver),
            keys,
        }
        .clamped()
    }

    pub fn to_json(self) -> Value {
        let level = |v: f32| (f64::from(v) * 100.0).round() / 100.0;
        let shortcuts = self
            .shortcuts()
            .map(|(k, v)| (k.into(), Value::from(v)))
            .collect::<serde_json::Map<_, _>>();
        json!({ "master": level(self.master), "music": level(self.music), "effects": level(self.effects),
            "voice":level(self.voice),"sfx":level(self.sfx),"ambience":level(self.ambience),"ui":level(self.ui),
            "fullscreen":self.fullscreen,"hudScale":self.hud_scale,"cameraSpeed":self.camera_speed,
            "edgePan":self.edge_pan,"reducedEffects":self.reduced_effects,"highContrast":self.high_contrast,
            "briefAlerts":self.brief_alerts,"frameLimit":self.frame_limit,"powerSaver":self.power_saver,"shortcuts":shortcuts })
    }

    pub fn save(self) -> std::io::Result<()> {
        let path = file().ok_or_else(|| {
            std::io::Error::new(std::io::ErrorKind::NotFound, "APPDATA is not set")
        })?;
        if let Some(dir) = path.parent() {
            std::fs::create_dir_all(dir)?;
        }
        // Keep the previous preferences if a disk fills or the application
        // is interrupted. Use the same sibling-file publication as saves.
        empire_host::replay::FileSaves::write(&path, self.to_json().to_string().as_bytes())
    }

    /// Levels kept within 0..=1 whatever a hand-edited file says.
    pub fn clamped(self) -> Self {
        let level = |v: f32| {
            if v.is_finite() {
                v.clamp(0.0, 1.0)
            } else {
                1.0
            }
        };

        Self {
            master: level(self.master),
            music: level(self.music),
            effects: level(self.effects),
            sfx: level(self.sfx),
            voice: level(self.voice),
            ambience: level(self.ambience),
            ui: level(self.ui),
            ..self
        }
    }

    pub fn gain(&self, bus: &str) -> f32 {
        self.master
            * match bus {
                "music" => self.music,
                "sfx" => self.effects * self.sfx,
                "voice" => self.effects * self.voice,
                "ui" => self.effects * self.ui,
                "ambience" => self.effects * self.ambience,
                _ => self.effects,
            }
    }
}

fn file() -> Option<PathBuf> {
    let appdata = std::env::var_os("APPDATA").filter(|path| !path.is_empty())?;
    Some(
        PathBuf::from(appdata)
            .join("ProjectEmpire")
            .join("player-settings.json"),
    )
}

#[cfg(test)]
#[test]
fn levels_read_clamp_and_split_music_from_the_rest() {
    let settings =
        PlayerSettings::default().merged(&json!({"master": 0.5, "music": 2, "fullscreen": true}));
    assert_eq!(
        settings,
        PlayerSettings {
            master: 0.5,
            music: 1.0,
            fullscreen: true,
            ..Default::default()
        }
    );
    assert_eq!(settings.gain("music"), 0.5);
    assert_eq!(
        PlayerSettings {
            effects: 0.2,
            ..settings
        }
        .gain("sfx"),
        0.1
    );
}

#[cfg(test)]
#[test]
fn trims_are_independent_and_old_effects_still_mutes_all_four() {
    let all = ["music", "voice", "ui", "sfx", "ambience"];
    for name in all {
        let settings = PlayerSettings::default().merged(&json!({ (name):0 }));
        for bus in all {
            assert_eq!(settings.gain(bus), if name == bus { 0. } else { 1. });
        }
    }
    let legacy = PlayerSettings::default().merged(&json!({"effects":0}));
    assert_eq!(legacy.gain("music"), 1.);
    for bus in &all[1..] {
        assert_eq!(legacy.gain(bus), 0.);
    }
}

#[cfg(test)]
#[test]
fn controls_survive_reload_without_accepting_collisions_or_reserved_keys() {
    let p=PlayerSettings::default().merged(&json!({"hudScale":125,"cameraSpeed":270,"edgePan":false,
        "frameLimit":60,"powerSaver":true,"reducedEffects":true,"briefAlerts":true,"highContrast":true,
        "shortcuts":{"jump_to_attack":"KeyY","stop":"KeyI"}}));
    assert_eq!(p.camera_speed, 200);
    assert_eq!(p.to_json()["shortcuts"]["stop"], "KeyI");
    assert_eq!(p, PlayerSettings::default().merged(&p.to_json()));
    assert_eq!(p, p.merged(&json!({"shortcuts":{"pause":"KeyI"}})));
    assert_eq!(
        p,
        p.merged(&json!({"shortcuts":{"pause":"KeyH","stop":"Escape"},"frameLimit":12}))
    );
}
