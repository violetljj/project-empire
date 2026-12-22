use std::{io, path::PathBuf};

use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime};
use empire_input::BattlefieldUiShortcut;

mod frames;

const QUICK_SLOT: &str = "quick";

pub(crate) fn data_directory() -> io::Result<PathBuf> {
    std::env::var_os("APPDATA")
        .filter(|path| !path.is_empty())
        .map(|path| PathBuf::from(path).join("ProjectEmpire"))
        .ok_or_else(|| io::Error::new(io::ErrorKind::NotFound, "找不到 Windows 应用数据目录"))
}

pub(super) fn update(
    mut commands: Commands,
    host: Option<ResMut<HostRuntime>>,
    mut frames: Local<frames::Frames>,
) {
    let Some(mut host) = host else {
        return;
    };
    frames.record(&host, host.is_added());
    if host.is_added() {
        match super::data_directory() {
            Ok(path) => {
                let _ = host.set_save_directory(path.join("saves"));
            }
            Err(error) => warn!("{error}"),
        }
    }
    if let Some(map) = host.take_loaded_map() {
        commands.insert_resource(BattlefieldMap::from(map));
        // Input resets on the host's load generation, including a reload
        // without a map change. Do not undo its new camera focus here.
        host.set_changed();
    }
}

pub(super) fn route_shortcuts(
    host: Option<Res<HostRuntime>>,
    mut shortcuts: ResMut<Messages<BattlefieldUiShortcut>>,
) {
    use BattlefieldUiShortcut::{QuickLoad, QuickSave};

    let Some(host) = host else {
        return;
    };
    // Input writes in Update and the HUD reads in the next PreUpdate. Only forward the
    // other shortcuts from this input frame, so quick actions have a single consumer.
    if !shortcuts
        .iter_current_update_messages()
        .any(|event| matches!(event, QuickSave | QuickLoad))
    {
        return;
    }
    // A relay match has no local slots. Leave these keys for the same HUD
    // explanation as the save/load menu shortcuts, rather than eating them.
    if host.lan_status().is_some() {
        return;
    }
    let current: Vec<_> = shortcuts.iter_current_update_messages().copied().collect();
    shortcuts.clear();
    for shortcut in current {
        match shortcut {
            QuickSave => {
                let _ = host.save_game(QUICK_SLOT.into(), Some("快速存档".into()));
            }
            QuickLoad => {
                // Only F8 follows the branch. A named slot picked in the
                // archive must always open the exact row the player chose.
                let slot = if host.archive_status().practice {
                    "practice-quick"
                } else {
                    QUICK_SLOT
                };
                let _ = host.load_game(slot.into());
            }
            other => {
                shortcuts.write(other);
            }
        }
    }
}
