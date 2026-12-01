//! Rendering and look (TASK-218, main agent): terrain, entities, animation, team colour, lighting, post.
//!
//! M1 starts with the risk lab (`lab.rs`): real GLBs, skinned animation, team colour and a unit count that
//! scales to thousands, measured by `diagnostics.rs`. The lab is replaced by the real battlefield later.
use bevy::prelude::*;

mod diagnostics;
mod lab;
mod slice;
pub mod look;
pub mod terrain;
pub mod tilt_shift;
pub mod vat;

pub struct RenderPlugin;

impl Plugin for RenderPlugin {
    fn build(&self, app: &mut App) {
        app.add_plugins((vat::VatPlugin, tilt_shift::TiltShiftPlugin, look::LookPlugin, terrain::TerrainPlugin, lab::LabPlugin, slice::SlicePlugin, diagnostics::DiagnosticsPlugin));
    }
}
