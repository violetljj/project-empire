//! The player's sound levels and window mode, changed from the pause menu's settings page and kept
//! between sessions in `%APPDATA%\ProjectEmpire\player-settings.json` beside the graphics choice (audit 4
//! P1-12). Levels scale the audio manifest's own bus mix: 1.0 is the mix as designed, 0.0 is silent.
use std::path::PathBuf;

use bevy::prelude::Resource;
use serde_json::{Value, json};

#[derive(Resource, Clone, Copy, PartialEq, Debug)]
pub struct PlayerSettings {
    pub master: f32,
    pub music: f32,
    /// Every bus but music: battle, ambience, interface and voices.
    pub effects: f32,
    pub fullscreen: bool,
}

impl Default for PlayerSettings {
    fn default() -> Self {
        Self { master: 1.0, music: 1.0, effects: 1.0, fullscreen: false }
    }
}

impl PlayerSettings {
    pub fn saved() -> Self {
        file()
            .and_then(|path| std::fs::read_to_string(path).ok())
            .and_then(|text| serde_json::from_str::<Value>(&text).ok())
            .map_or_else(Self::default, |value| Self::default().merged(&value))
    }

    /// These settings with whatever fields `value` carries (the file, or the page's change).
    pub fn merged(self, value: &Value) -> Self {
        let level = |key: &str, old: f32| value[key].as_f64().map_or(old, |v| v as f32);
        Self {
            master: level("master", self.master),
            music: level("music", self.music),
            effects: level("effects", self.effects),
            fullscreen: value["fullscreen"].as_bool().unwrap_or(self.fullscreen),
        }
        .clamped()
    }

    pub fn to_json(self) -> Value {
        // Hundredths, as the page's sliders step: 0.4, not 0.4000000059604645.
        let level = |v: f32| (f64::from(v) * 100.0).round() / 100.0;
        json!({ "master": level(self.master), "music": level(self.music), "effects": level(self.effects), "fullscreen": self.fullscreen })
    }

    pub fn save(self) -> std::io::Result<()> {
        let path = file().ok_or_else(|| std::io::Error::new(std::io::ErrorKind::NotFound, "APPDATA is not set"))?;
        if let Some(dir) = path.parent() {
            std::fs::create_dir_all(dir)?;
        }
        std::fs::write(path, self.to_json().to_string())
    }

    /// Levels kept within 0..=1 whatever a hand-edited file says.
    pub fn clamped(self) -> Self {
        let level = |v: f32| if v.is_finite() { v.clamp(0.0, 1.0) } else { 1.0 };
        Self { master: level(self.master), music: level(self.music), effects: level(self.effects), ..self }
    }

    /// The gain a bus plays at on top of the manifest's mix.
    pub fn gain(&self, bus: &str) -> f32 {
        self.master * if bus == "music" { self.music } else { self.effects }
    }
}

fn file() -> Option<PathBuf> {
    let appdata = std::env::var_os("APPDATA").filter(|path| !path.is_empty())?;
    Some(PathBuf::from(appdata).join("ProjectEmpire").join("player-settings.json"))
}

#[cfg(test)]
#[test]
fn levels_read_clamp_and_split_music_from_the_rest() {
    let settings = PlayerSettings::default().merged(&json!({"master": 0.5, "music": 2, "fullscreen": true}));
    assert_eq!(settings, PlayerSettings { master: 0.5, music: 1.0, effects: 1.0, fullscreen: true });
    assert_eq!(settings.gain("music"), 0.5);
    assert_eq!(PlayerSettings { effects: 0.2, ..settings }.gain("sfx"), 0.1);
}
