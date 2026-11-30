//! Simulation host (TASK-223, Codex): fixed 20 TPS sim thread, speed control, double-buffered world state, event channel, replays and saves.
use bevy::prelude::*;

pub struct HostPlugin;

impl Plugin for HostPlugin {
    fn build(&self, _app: &mut App) {}
}
