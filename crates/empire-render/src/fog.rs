//! Fog of war for the battlefield ground (ART_DIRECTION §9).
//!
//! The local player's view carries one fog byte per tile (0 unexplored, 1 explored, 2 in view). Each frame
//! the tiles ease toward their target so vision opens and closes over a fifth of a second instead of
//! snapping, and the result goes into a small R8 texture that `terrain.wesl` reads. Entities are already
//! filtered by the host's visibility rules; this only shades the ground.
use bevy::asset::RenderAssetUsages;
use bevy::image::{ImageAddressMode, ImageFilterMode, ImageSampler, ImageSamplerDescriptor};
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};

use empire_client_core::HostRuntime;

/// The fog texture `battlefield.rs` created for the ground material.
#[derive(Resource)]
pub struct FogImage(pub Handle<Image>);

pub struct FogPlugin;

impl Plugin for FogPlugin {
    fn build(&self, app: &mut App) {
        if super::scene() == super::Scene::Battlefield {
            app.add_systems(Update, ease_fog);
        }
    }
}

/// A black (all unexplored) single-channel texture, linearly filtered, one texel per tile.
pub fn fog_image(width: u32, height: u32) -> Image {
    let mut image = Image::new(
        Extent3d { width, height, depth_or_array_layers: 1 },
        TextureDimension::D2,
        vec![0; (width * height) as usize],
        TextureFormat::R8Unorm,
        RenderAssetUsages::RENDER_WORLD | RenderAssetUsages::MAIN_WORLD,
    );
    image.sampler = ImageSampler::Descriptor(ImageSamplerDescriptor {
        address_mode_u: ImageAddressMode::ClampToEdge,
        address_mode_v: ImageAddressMode::ClampToEdge,
        mag_filter: ImageFilterMode::Linear,
        min_filter: ImageFilterMode::Linear,
        ..default()
    });
    image
}

/// Target brightness per fog state: unexplored, explored, in view.
const LEVELS: [f32; 3] = [0.0, 0.5, 1.0];
/// Easing rate: about 95% of the way in 0.2 s.
const RATE: f32 = 15.0;

fn ease_fog(
    runtime: Option<Res<HostRuntime>>,
    fog: Option<Res<FogImage>>,
    time: Res<Time>,
    mut images: ResMut<Assets<Image>>,
    mut level: Local<Vec<f32>>,
    mut clear: Local<Option<bool>>,
) {
    let (Some(runtime), Some(fog)) = (runtime, fog) else { return };
    let sample = runtime.sample_view();
    let Some(view) = sample.current.player_view.as_ref() else { return };
    // `EMPIRE_LOOKDEV_FOG=clear` shades every tile as in view (look-dev of scenery; units stay filtered).
    let clear = *clear.get_or_insert_with(|| std::env::var("EMPIRE_LOOKDEV_FOG").is_ok_and(|v| v == "clear"));
    let state = |s: u8| if clear { 2 } else { usize::from(s.min(2)) };
    let mut changed = false;
    if fog.is_changed() || level.len() != view.fog.len() {
        // First frame: start from the truth, no fade-in from black over the whole map.
        *level = view.fog.iter().map(|&s| LEVELS[state(s)]).collect();
        changed = true;
    }
    let k = 1.0 - (-RATE * time.delta_secs()).exp();
    for (value, &fog_state) in level.iter_mut().zip(&view.fog) {
        let target = LEVELS[state(fog_state)];
        if (*value - target).abs() > 0.002 {
            *value += (target - *value) * k;
            changed = true;
        } else if *value != target {
            *value = target;
            changed = true;
        }
    }
    if !changed {
        return;
    }
    let Some(mut image) = images.get_mut(&fog.0) else { return };
    if let Some(data) = image.data.as_mut()
        && data.len() == level.len()
    {
        for (byte, value) in data.iter_mut().zip(level.iter()) {
            *byte = (value * 255.0).round() as u8;
        }
    }
}
