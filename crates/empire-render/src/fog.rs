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

use crate::regiments::BattleReports;

/// The fog texture `battlefield.rs` created for the ground material.
#[derive(Resource)]
pub struct FogImage(pub Handle<Image>);

pub struct FogPlugin;

impl Plugin for FogPlugin {
    fn build(&self, app: &mut App) {
        load_shader_library!(app, "finish.wesl");
        load_shader_library!(app, "veil.wesl");
        load_shader_library!(app, "daylight.wesl");
        load_shader_library!(app, "river.wesl");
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
    reports: Res<BattleReports>,
    fog: Option<Res<FogImage>>,
    time: Res<Time>,
    mut images: ResMut<Assets<Image>>,
    mut frontier: Local<Frontier>,
    mut clear: Local<Option<bool>>,
) {
    let (Some(sample), Some(fog)) = (reports.sample.as_ref(), fog) else { return };
    let Some(view) = sample.current.player_view.as_ref() else { return };
    // `EMPIRE_LOOKDEV_FOG=clear` shades every tile as in view (look-dev of scenery; units stay filtered).
    let clear = *clear.get_or_insert_with(|| std::env::var("EMPIRE_LOOKDEV_FOG").is_ok_and(|v| v == "clear"));
    let cells = view.fog.as_slice();
    let reset = reports.reloaded || fog.is_changed() || frontier.level.len() != cells.len();
    let k = 1.0 - (-RATE * time.delta_secs()).exp();
    if !reset && (clear || !frontier.advance(cells, k)) {
        return;
    }
    // A tracked mutable dereference requests a full upload. Delay the
    // notification until we know the quantized bytes actually changed.
    let Some(mut image) = images.get_mut(&fog.0) else { return };
    let width = image.width() as usize;
    let pixels = &mut image.bypass_change_detection().data;
    let Some(data) = pixels.as_mut().filter(|d| d.len() == cells.len() * 4) else { return };
    if reset {
        frontier.reset(cells, clear);
        pack(data, width, &frontier.level);
    } else if !frontier.publish(data, width) {
        return;
    }
    // Emit Bevy's normal modification event after a successful edit.
    let _ = image.into_inner();
}

const FADING: u8 = 1;
const QUEUED: u8 = 2;

/// A change in one visibility byte affects a single interpolator and, after
/// filtering, at most nine output pixels. Do not re-filter a whole map when
/// one scout moves. Compare actual bytes, not ticks (load/rewind can reuse a tick).
#[derive(Default)]
struct Frontier {
    level: Vec<f32>,
    target: Vec<u8>,
    flags: Vec<u8>,
    active: Vec<usize>,
    pixels: Vec<usize>,
}

impl Frontier {
    fn reset(&mut self, cells: &[u8], clear: bool) {
        self.level = cells.iter().map(|&s| if clear { 1.0 } else { LEVELS[usize::from(s.min(2))] }).collect();
        self.target = cells.to_vec();
        self.flags = vec![0; cells.len()];
        self.active.clear();
        self.pixels.clear();
    }

    fn advance(&mut self, cells: &[u8], k: f32) -> bool {
        if self.target != cells {
            for (chunk, (old, new)) in self.target.chunks_mut(64).zip(cells.chunks(64)).enumerate() {
                if old == new {
                    continue;
                }
                for (offset, (a, &b)) in old.iter_mut().zip(new).enumerate() {
                    let i = chunk * 64 + offset;
                    if *a != b && self.flags[i] & FADING == 0 {
                        self.flags[i] |= FADING;
                        self.active.push(i);
                    }
                    *a = b;
                }
            }
        }
        // Retain the final snap for one publication before retiring a cell.
        self.active.retain(|&i| {
            let value = &mut self.level[i];
            let target = LEVELS[usize::from(self.target[i].min(2))];
            if *value == target {
                self.flags[i] &= !FADING;
                return false;
            }
            if (*value - target).abs() > 0.002 {
                *value += (target - *value) * k;
            } else {
                *value = target;
            }
            true
        });
        !self.active.is_empty()
    }

    fn publish(&mut self, data: &mut [u8], width: usize) -> bool {
        let height = self.level.len() / width;
        if self.active.len() > self.level.len() / 6 {
            // Large reveals and spectator switches are more cache-friendly as a sweep.
            pack(data, width, &self.level);
            return true;
        }
        for &index in &self.active {
            let (x, y) = (index % width, index / width);
            for z in y.saturating_sub(1)..=(y + 1).min(height - 1) {
                for col in x.saturating_sub(1)..=(x + 1).min(width - 1) {
                    let i = z * width + col;
                    if self.flags[i] & QUEUED == 0 {
                        self.flags[i] |= QUEUED;
                        self.pixels.push(i);
                    }
                }
            }
        }
        let mut changed = false;
        for i in self.pixels.drain(..) {
            self.flags[i] &= !QUEUED;
            let next = filtered(&self.level, width, height, i % width, i / width);
            let dst = &mut data[i * 4..i * 4 + 2];
            if *dst != next {
                dst.copy_from_slice(&next);
                changed = true;
            }
        }
        changed
    }
}

// Resolve the two fronts separately. Blurring a single three-state value
// produces a false strip of "remembered" terrain where sight meets darkness.
// The centre retains a majority: a point sample at 0.5 still distinguishes
// unknown cells from known ones for territorial ink, even in one-cell holes.
fn pack(data: &mut [u8], width: usize, level: &[f32]) {
    let height = level.len() / width;
    for z in 0..height {
        for x in 0..width {
            let i = 4 * (z * width + x);
            data[i..i + 2].copy_from_slice(&filtered(level, width, height, x, z));
        }
    }
}

fn filtered(level: &[f32], width: usize, height: usize, x: usize, z: usize) -> [u8; 2] {
    let channels = |i: usize| {
        let v = level[i] * 2.;
        Vec2::new(v.min(1.), (v - 1.).max(0.))
    };
    let up = z.saturating_sub(1) * width;
    let down = (z + 1).min(height - 1) * width;
    let row = z * width;
    let l = x.saturating_sub(1);
    let r = (x + 1).min(width - 1);
    let along = channels(row + l) + channels(row + r) + channels(up + x) + channels(down + x);
    let across = channels(up + l) + channels(up + r) + channels(down + l) + channels(down + r);
    let c = channels(row + x) * 0.54 + along * 0.085 + across * 0.03;
    [(255. * c.x).round() as u8, (255. * c.y).round() as u8]
}

#[test]
fn moving_fog_matches_dense_filter_at_every_frame_including_reversals() {
    let mut front = Frontier::default();
    for (w, h) in [(1, 1), (1, 21), (37, 1), (17, 11), (96, 96)] {
        let mut cells = vec![0u8; w * h];
        front.reset(&cells, false);
        let mut expected = vec![0.0f32; cells.len()];
        let mut image = vec![79; cells.len() * 4];
        pack(&mut image, w, &expected);
        let mut reference = image.clone();
        for step in 0..128 {
            let k = [0.09, 0.18, 0.31, 0.7][step % 4];
            if step < 48 {
                let i = (step * 13) % cells.len();
                cells[i] = (cells[i] + 1) % 3;
                cells[0] = (step % 3) as u8;
                if step == 24 {
                    cells.fill(2);
                }
            }
            if front.advance(&cells, k) {
                front.publish(&mut image, w);
            }
            for (v, &s) in expected.iter_mut().zip(&cells) {
                let t = LEVELS[s as usize];
                if (*v - t).abs() > 0.002 {
                    *v += (t - *v) * k;
                } else {
                    *v = t;
                }
            }
            pack(&mut reference, w, &expected);
            assert_eq!(front.level, expected);
            assert_eq!(image, reference);
        }
        assert!(front.active.is_empty());
    }
}

#[test]
fn fog_filters_keep_unknown_cells_unmarked_and_sight_inside_exploration() {
    let mut pixels = [71; 100];
    let mut level = [1.; 25];
    pack(&mut pixels, 5, &level);
    assert!(pixels.as_chunks::<4>().0.iter().all(|p| *p == [255, 255, 71, 71]));
    level[12] = 0.;
    pack(&mut pixels, 5, &level);
    assert!(pixels[48] < 128);
    assert!(pixels[44] > 128 && pixels[44] < 255);
    assert_eq!(&pixels[..2], &[255, 255]);
    level.fill(0.);
    level[12] = 0.5;
    pack(&mut pixels, 5, &level);
    assert!(pixels[48] >= 128);
    assert!(pixels.as_chunks::<4>().0.iter().all(|p| p[1] == 0));
    level[11] = 1.;
    level[13] = 0.72;
    pack(&mut pixels, 5, &level);
    assert!(pixels.as_chunks::<4>().0.iter().all(|p| p[0] >= p[1] && p[2..] == [71, 71]));
    assert!(pixels[53] > 0 && pixels[53] < pixels[45]);
}
