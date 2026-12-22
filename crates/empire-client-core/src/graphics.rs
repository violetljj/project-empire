//! The player's graphics quality: high, medium or low. The renderer applies it (`empire-render`'s
//! `quality.rs`), the settings menu changes it, and it is kept between sessions in
//! `%APPDATA%\ProjectEmpire\graphics.txt`. `EMPIRE_GRAPHICS=high|medium|low` overrides the saved choice
//! for measurements.
use std::path::PathBuf;

use bevy::prelude::Resource;

#[derive(Resource, Clone, Copy, PartialEq, Eq, Debug, Default)]
pub enum GraphicsQuality {
    #[default]
    High,
    Medium,
    Low,
}

impl GraphicsQuality {
    pub fn id(self) -> &'static str {
        match self {
            Self::High => "high",
            Self::Medium => "medium",
            Self::Low => "low",
        }
    }

    pub fn parse(id: &str) -> Option<Self> {
        match id.trim() {
            "high" => Some(Self::High),
            "medium" => Some(Self::Medium),
            "low" => Some(Self::Low),
            _ => None,
        }
    }

    /// The measurement override, then the player's last choice.
    pub fn saved() -> Option<Self> {
        if let Some(quality) = std::env::var("EMPIRE_GRAPHICS").ok().and_then(|id| Self::parse(&id)) {
            return Some(quality);
        }
        std::fs::read_to_string(file()?).ok().and_then(|id| Self::parse(&id))
    }

    pub fn save(self) -> std::io::Result<()> {
        let path = file().ok_or_else(|| std::io::Error::new(std::io::ErrorKind::NotFound, "APPDATA is not set"))?;
        if let Some(dir) = path.parent() {
            std::fs::create_dir_all(dir)?;
        }
        empire_host::replay::FileSaves::write(&path, self.id().as_bytes())
    }
}

fn file() -> Option<PathBuf> {
    let appdata = std::env::var_os("APPDATA").filter(|path| !path.is_empty())?;
    Some(PathBuf::from(appdata).join("ProjectEmpire").join("graphics.txt"))
}

#[cfg(test)]
#[test]
fn ids_round_trip() {
    for quality in [GraphicsQuality::High, GraphicsQuality::Medium, GraphicsQuality::Low] {
        assert_eq!(GraphicsQuality::parse(quality.id()), Some(quality));
    }
    assert_eq!(GraphicsQuality::parse("ultra"), None);
}
