//! Tilt-shift miniature post effect (ART_DIRECTION §7). Put `TiltShift` on the camera; the "tactical
//! clarity" setting (§8) removes it.
use bevy::asset::embedded_asset;
use bevy::core_pipeline::fullscreen_material::{FullscreenMaterial, FullscreenMaterialPlugin};
use bevy::prelude::*;
use bevy::render::extract_component::ExtractComponent;
use bevy::render::render_resource::ShaderType;
use bevy::render::RenderApp;
use bevy::shader::ShaderRef;

#[derive(Component, ExtractComponent, Clone, Copy, ShaderType)]
#[extract_app(RenderApp)]
pub struct TiltShift {
    /// Screen-space centre of the sharp band (0 top, 1 bottom).
    pub center: f32,
    /// Half-height of the fully sharp band.
    pub band: f32,
    /// Distance over which the blur ramps to full strength.
    pub falloff: f32,
    /// Blur radius at full strength, in pixels.
    pub max_radius: f32,
}

impl Default for TiltShift {
    /// Gentle: the middle 44% of the screen stays sharp, the outer edges soften to a 7 px blur.
    fn default() -> Self {
        Self { center: 0.52, band: 0.22, falloff: 0.30, max_radius: 7.0 }
    }
}

impl FullscreenMaterial for TiltShift {
    fn fragment_shader() -> ShaderRef {
        "embedded://empire_client/render/tilt_shift.wesl".into()
    }
}

pub struct TiltShiftPlugin;

impl Plugin for TiltShiftPlugin {
    fn build(&self, app: &mut App) {
        embedded_asset!(app, "tilt_shift.wesl");
        app.add_plugins(FullscreenMaterialPlugin::<TiltShift>::default());
    }
}
