//! Rendering and look (TASK-218, main agent): terrain, entities, animation, team colour, lighting, post.
//!
//! M1 starts with the risk lab (`lab.rs`): real GLBs, skinned animation, team colour and a unit count that
//! scales to thousands, measured by `diagnostics.rs`. The lab is replaced by the real battlefield later.
use bevy::prelude::*;

mod diagnostics;
mod lab;
mod look;

pub struct RenderPlugin;

impl Plugin for RenderPlugin {
    fn build(&self, app: &mut App) {
        app.add_plugins((look::LookPlugin, lab::LabPlugin, diagnostics::DiagnosticsPlugin));
    }
}
