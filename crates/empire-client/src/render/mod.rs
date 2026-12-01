//! Rendering and look (TASK-218, main agent): terrain, entities, animation, team colour, lighting, post.
//!
//! M1 starts with the risk lab (`lab.rs`): real GLBs, skinned animation, team colour and a unit count that
//! scales to thousands, measured by `diagnostics.rs`. The lab is replaced by the real battlefield later.
use bevy::prelude::*;

mod actors;
mod battlefield;
mod diagnostics;
mod feedback;
pub mod fog;
mod fog_material;
mod lab;
mod marks;
mod slice;
pub mod look;
pub mod terrain;
pub mod tilt_shift;
pub mod vat;

pub struct RenderPlugin;

impl Plugin for RenderPlugin {
    fn build(&self, app: &mut App) {
        app.add_plugins((vat::VatPlugin, tilt_shift::TiltShiftPlugin, look::LookPlugin, terrain::TerrainPlugin, lab::LabPlugin, slice::SlicePlugin, battlefield::BattlefieldPlugin, actors::ActorsPlugin, fog::FogPlugin, fog_material::FogMaterialPlugin, marks::MarksPlugin, diagnostics::DiagnosticsPlugin));
    }
}

/// What the client shows: the live battlefield (default), or a review scene via `EMPIRE_SCENE`
/// (`lab` for the TASK-218 risk lab, `slice` for the Blackwood asset review).
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Scene {
    Battlefield,
    Lab,
    Slice,
}

pub fn scene() -> Scene {
    match std::env::var("EMPIRE_SCENE").as_deref() {
        Ok("lab") => Scene::Lab,
        Ok("slice") => Scene::Slice,
        _ => Scene::Battlefield,
    }
}
