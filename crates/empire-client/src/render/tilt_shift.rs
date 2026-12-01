//! Tilt-shift miniature post effect (ART_DIRECTION §7). Put `TiltShift` on the camera; the "tactical
//! clarity" setting (§8) removes it.
use bevy::asset::embedded_asset;
use bevy::core_pipeline::fullscreen_material::{FullscreenMaterial, FullscreenMaterialPlugin};
use bevy::core_pipeline::schedule::Core3dSystems;
use bevy::ecs::{schedule::ScheduleConfigs, system::BoxedSystem};
use bevy::post_process::bloom::bloom;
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
    /// Restrained (judged on the live battlefield): the middle 60% of the screen stays sharp and the
    /// edges soften to at most 4 px, so units near the top and bottom of the frame stay readable
    /// (ART_DIRECTION §8) while the frame still reads as a miniature.
    fn default() -> Self {
        Self { center: 0.50, band: 0.30, falloff: 0.28, max_radius: 4.0 }
    }
}

impl TiltShift {
    /// `EMPIRE_TILTSHIFT=off` removes the effect; `center,band,falloff,max_radius` overrides it for look
    /// review without a rebuild. Unset: the default.
    pub fn from_env() -> Option<Self> {
        match std::env::var("EMPIRE_TILTSHIFT").as_deref() {
            Ok("off") => None,
            Ok(values) => {
                let v: Vec<f32> = values.split(',').filter_map(|x| x.trim().parse().ok()).collect();
                match v[..] {
                    [center, band, falloff, max_radius] => Some(Self { center, band, falloff, max_radius }),
                    _ => Some(Self::default()),
                }
            }
            Err(_) => Some(Self::default()),
        }
    }
}

impl FullscreenMaterial for TiltShift {
    fn fragment_shader() -> ShaderRef {
        "embedded://empire_client/render/tilt_shift.wesl".into()
    }

    fn schedule_configs(system: ScheduleConfigs<BoxedSystem>) -> ScheduleConfigs<BoxedSystem> {
        // The HDR passes share the view's ping-pong textures through read-only ECS access.
        system
            .in_set(Core3dSystems::PostProcess)
            .after_ignore_deferred(Core3dSystems::EarlyPostProcess)
            .before_ignore_deferred(bloom)
    }
}

pub struct TiltShiftPlugin;

impl Plugin for TiltShiftPlugin {
    fn build(&self, app: &mut App) {
        embedded_asset!(app, "tilt_shift.wesl");
        app.add_plugins(FullscreenMaterialPlugin::<TiltShift>::default());
    }
}
