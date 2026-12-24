//! Graphics quality (high, medium, low): what each setting gives up, applied live when the player
//! changes it in the settings menu. High is the look as designed (docs/ART_DIRECTION.md).
//!
//! The order of what goes follows what it costs and what it shows (late game on Blackwood Pass at
//! 1080p, see docs/PROJECT_BOARD.md): the low mist's ray march and SSAO's sampling are the large
//! fixed costs and read least at play zoom; shadows stay at every setting, the low one keeps a
//! single coarser cascade, because a miniature without shadows no longer stands on the table.
use bevy::anti_alias::smaa::{Smaa, SmaaPreset};
use bevy::light::{DirectionalLightShadowMap, VolumetricFog, VolumetricLight};
use bevy::core_pipeline::prepass::{DepthPrepass, NormalPrepass};
use bevy::pbr::{ScreenSpaceAmbientOcclusion, ScreenSpaceAmbientOcclusionQualityLevel};
use bevy::prelude::*;
use bevy::render::renderer::RenderAdapterInfo;
use empire_client_core::GraphicsQuality;
use wgpu_types::DeviceType;

use super::look::{shadow_cascades, volumetric_fog};

pub struct QualityPlugin;

impl Plugin for QualityPlugin {
    fn build(&self, app: &mut App) {
        app.add_systems(Update, apply.run_if(resource_changed::<GraphicsQuality>));
    }

    fn finish(&self, app: &mut App) {
        // RenderPlugin has now resolved the real adapter, even after fallback.
        // This is an initial choice only: never overwrite a saved preference.
        let adapter = app.world().get_resource::<RenderAdapterInfo>().map(|a| a.device_type);
        let selected = initial_quality(GraphicsQuality::saved(), adapter);
        app.insert_resource(selected);
    }
}

fn initial_quality(saved: Option<GraphicsQuality>, adapter: Option<DeviceType>) -> GraphicsQuality {
    saved.unwrap_or(match adapter {
        Some(DeviceType::IntegratedGpu | DeviceType::Cpu) => GraphicsQuality::Low,
        _ => GraphicsQuality::default(),
    })
}

struct Setting {
    /// Ray-march steps of the low mist; none drops the volume.
    mist_steps: Option<u32>,
    ssao: Option<ScreenSpaceAmbientOcclusionQualityLevel>,
    shadow_map: usize,
    cascades: usize,
}

fn setting(quality: GraphicsQuality) -> Setting {
    match quality {
        GraphicsQuality::High => Setting { mist_steps: Some(24), ssao: Some(ScreenSpaceAmbientOcclusionQualityLevel::High), shadow_map: 4096, cascades: 2 },
        GraphicsQuality::Medium => Setting { mist_steps: Some(16), ssao: Some(ScreenSpaceAmbientOcclusionQualityLevel::Low), shadow_map: 2048, cascades: 2 },
        GraphicsQuality::Low => Setting { mist_steps: None, ssao: None, shadow_map: 1024, cascades: 1 },
    }
}

fn apply(
    mut commands: Commands,
    quality: Res<GraphicsQuality>,
    cameras: Query<Entity, With<Camera3d>>,
    suns: Query<Entity, With<DirectionalLight>>,
) {
    let s = setting(*quality);
    for camera in &cameras {
        let mut camera = commands.entity(camera);
        camera.insert(Smaa {
            preset: if *quality == GraphicsQuality::High { SmaaPreset::Ultra } else { SmaaPreset::High },
        });
        match s.mist_steps {
            Some(steps) => camera.insert(volumetric_fog(steps)),
            None => camera.remove::<VolumetricFog>(),
        };
        match s.ssao {
            Some(level) => camera.insert((ScreenSpaceAmbientOcclusion { quality_level: level, ..default() }, NormalPrepass)),
            // The depth prepass stays without SSAO: the forest's main pass leans on it.
            None => camera.remove::<(ScreenSpaceAmbientOcclusion, NormalPrepass)>().insert(DepthPrepass),
        };
    }
    for sun in &suns {
        let mut sun = commands.entity(sun);
        sun.insert(shadow_cascades(s.cascades));
        if s.mist_steps.is_some() {
            sun.insert(VolumetricLight);
        } else {
            sun.remove::<VolumetricLight>();
        }
    }
    commands.insert_resource(DirectionalLightShadowMap { size: s.shadow_map });
    info!(target: "empire_client::render::quality", "graphics quality: {}", quality.id());
}


#[test]
fn automatic_quality_is_only_a_starting_point_for_shared_memory_devices() {
    use GraphicsQuality::{High, Low, Medium};
    use DeviceType::{Cpu, DiscreteGpu, IntegratedGpu};
    assert_eq!(initial_quality(None, Some(IntegratedGpu)), Low);
    assert_eq!(initial_quality(None, Some(Cpu)), Low);
    assert_eq!(initial_quality(None, Some(DiscreteGpu)), High);
    assert_eq!(initial_quality(None, None), High);
    assert_eq!(initial_quality(Some(High), Some(IntegratedGpu)), High);
    assert_eq!(initial_quality(Some(Medium), Some(Cpu)), Medium);
    assert_eq!(initial_quality(Some(Low), Some(DiscreteGpu)), Low);
}
