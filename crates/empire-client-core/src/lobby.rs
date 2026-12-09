//! The in-window skirmish lobby: the host offers a catalog, the HUD page answers with a choice.
use bevy::prelude::Resource;
use serde_json::Value;

/// Inserted by the host while no match is running: `lobby.rs::picker_data`, plus `saved` (the last
/// settings). The HUD shows the lobby page while this exists and no `HostRuntime` does.
#[derive(Resource)]
pub struct LobbyCatalog(pub Value);

/// What the lobby page sent: `{action:'skirmish', settings}`, `{action:'lan'}` or `{action:'cancel'}`.
/// Written by the HUD, consumed and removed by the host.
#[derive(Resource)]
pub struct LobbyChoice(pub Value);
