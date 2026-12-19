//! Fog of war for the battlefield ground (ART_DIRECTION §9).
//!
//! The local player's view carries one fog byte per tile (0 unexplored, 1 explored, 2 in view). Each frame
//! the tiles ease toward their target so vision opens and closes over a fifth of a second instead of
//! snapping. The first two channels are shared by scenery and the ground; BA carry the filtered
//! viewer's tree imprints (canopy/soil.rs). Neither writer disturbs the other's channels.
use bevy::asset::RenderAssetUsages;
use bevy::image::{ImageAddressMode, ImageFilterMode, ImageSampler, ImageSamplerDescriptor};
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};
use bevy::shader::load_shader_library;

use empire_client_core::HostRuntime;

/// The fog texture `battlefield.rs` created for the ground material.
#[derive(Resource)]
pub struct FogImage(pub Handle<Image>);

pub struct FogPlugin;

impl Plugin for FogPlugin {
    fn build(&self, app: &mut App) {
        load_shader_library!(app, "veil.wesl");
        if super::scene() == super::Scene::Battlefield {
            // The very last terrain vertices meet this low, cool ambient value.
            // No full-screen pass or geometry outside the playable board.
            app.insert_resource(ClearColor(Color::linear_rgb(0.009, 0.014, 0.021)))
                .add_systems(Update, ease_fog);
        }
    }
}

/// Red: explored relief. Green: live sight. A single filtered read serves both.
pub fn fog_image(width: u32, height: u32) -> Image {
    let mut image = Image::new(
        Extent3d { width, height, depth_or_array_layers: 1 },
        TextureDimension::D2,
        vec![0; (width * height * 4) as usize],
        TextureFormat::Rgba8Unorm,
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
    let width = image.width() as usize;
    if let Some(data) = image.data.as_mut() && data.len() == level.len() * 4 {
        pack(data, width, &level);
    }
}

// Resolve the two fronts separately. Blurring a single three-state value
// produces a false strip of "remembered" terrain where sight meets darkness.
// The centre retains a majority: a point sample at 0.5 still distinguishes
// unknown cells from known ones for territorial ink, even in one-cell holes.
fn pack(data: &mut [u8], width: usize, level: &[f32]) {
    let height = level.len() / width;
    let channels = |i: usize| {
        let x = level[i] * 2.;
        Vec2::new(x.min(1.), (x - 1.).max(0.))
    };
    for z in 0..height {
        let up = z.saturating_sub(1) * width;
        let down = (z + 1).min(height - 1) * width;
        let row = z * width;
        for x in 0..width {
            let l = x.saturating_sub(1);
            let r = (x + 1).min(width - 1);
            let along = channels(row + l) + channels(row + r) + channels(up + x) + channels(down + x);
            let across = channels(up + l) + channels(up + r) + channels(down + l) + channels(down + r);
            let c = channels(row + x) * 0.54 + along * 0.085 + across * 0.03;
            let offset = 4 * (row + x);
            data[offset] = (255. * c.x).round() as u8;
            data[offset + 1] = (255. * c.y).round() as u8;
        }
    }
}

#[test]
fn fog_filters_keep_unknown_cells_unmarked_and_sight_inside_exploration() {
    let mut pixels = [71; 100];
    let mut level = [1.; 25];
    pack(&mut pixels, 5, &level);
    assert!(pixels.chunks_exact(4).all(|p| p == [255, 255, 71, 71]));
    level[12] = 0.;
    pack(&mut pixels, 5, &level);
    assert!(pixels[48] < 128);
    assert!(pixels[44] > 128 && pixels[44] < 255);
    assert_eq!(&pixels[..2], &[255, 255]);
    level.fill(0.);
    level[12] = 0.5;
    pack(&mut pixels, 5, &level);
    assert!(pixels[48] >= 128);
    assert!(pixels.chunks_exact(4).all(|p| p[1] == 0));
    level[11] = 1.;
    level[13] = 0.72;
    pack(&mut pixels, 5, &level);
    assert!(pixels.chunks_exact(4).all(|p| p[0] >= p[1] && p[2..] == [71, 71]));
    assert!(pixels[53] > 0 && pixels[53] < pixels[45]);
}
