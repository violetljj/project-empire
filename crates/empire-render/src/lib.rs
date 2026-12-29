//! Rendering and look (TASK-218, main agent): terrain, entities, animation, team colour, lighting, post.
//!
//! M1 starts with the risk lab (`lab.rs`): real GLBs, skinned animation, team colour and a unit count that
//! scales to thousands, measured by `diagnostics.rs`. The lab is replaced by the real battlefield later.
use bevy::prelude::*;
use bevy::render::{
    Render, RenderApp, RenderSystems,
    camera::ExtractedCamera,
    view::{ViewTarget, window::create_surfaces},
};

mod actors;
pub mod checkout_png;
mod architecture;
mod life;
mod street_life;
mod harvest;
mod siege_life;
mod aftermath;
mod wildlife;
mod wonders;
mod heritage;
mod meridian;
mod afloat;
mod battlefield;
mod building_atlas;
mod canopy;
mod diagnostics;
mod estates;
mod feedback;
mod houses;
mod landmarks;
pub mod fog;
mod fog_material;
mod grove;
mod opaque_ready;
mod lab;
mod marks;
mod survey;
mod mechanic_marks;
mod mips;
pub mod opening;
mod placeholder;
mod plumes;
mod quality;
mod regions;
mod regiments;
mod ruin;
mod slice;
mod state_models;
mod traffic;
mod wards;
pub mod look;
pub mod terrain;
pub mod tilt_shift;
pub mod vat;
mod wind;

pub struct RenderPlugin;

/// Dial back bright accents and transient particles without hiding alerts.
#[derive(Resource, Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct ReducedEffects(pub bool);

impl Plugin for RenderPlugin {
    fn build(&self, app: &mut App) {
        app.init_resource::<ReducedEffects>();
        app.add_plugins((vat::VatPlugin, tilt_shift::TiltShiftPlugin, look::LookPlugin, terrain::TerrainPlugin, lab::LabPlugin, building_atlas::BuildingAtlasPlugin, slice::SlicePlugin, battlefield::BattlefieldPlugin, actors::ActorsPlugin, fog::FogPlugin, fog_material::FogMaterialPlugin, marks::MarksPlugin, regiments::RegimentsPlugin, mips::MipsPlugin, diagnostics::DiagnosticsPlugin));
        app.add_plugins((wind::WindPlugin, regions::RegionsPlugin, estates::EstatesPlugin, wards::WardsPlugin, mechanic_marks::MechanicMarksPlugin, quality::QualityPlugin));
        app.add_plugins((architecture::ArchitecturePlugin, life::LifePlugin));
        if scene() == Scene::Battlefield {
            opaque_ready::install(app);
            street_life::install(app);
            harvest::install(app);
            traffic::install(app);
            siege_life::install(app);
            aftermath::install(app);
            wildlife::install(app);
            wonders::install(app);
            heritage::install(app);
            meridian::install(app);
        }
        grove::install(app);
        ruin::install(app);
        if let Some(render_app) = app.get_sub_app_mut(RenderApp) {
            render_app.add_systems(
                Render,
                release_inactive_view_targets
                    .in_set(RenderSystems::PrepareViews)
                    .before(create_surfaces),
            );
        }
    }
}

fn release_inactive_view_targets(
    mut commands: Commands,
    targets: Query<Entity, (With<ViewTarget>, Without<ExtractedCamera>)>,
) {
    // At zero size, Bevy removes the extracted camera before its resize cleanup can
    // find this view target. DXGI needs the old swap chain reference released first.
    for entity in &targets {
        commands.entity(entity).remove::<ViewTarget>();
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
