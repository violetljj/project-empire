//! Model textures arrive from glTF as PNGs with one level, though their samplers ask for trilinear
//! filtering. Without mips a roof or a crown a few pixels across picks texels at random: coloured grain
//! that crawls when the camera moves, and a texture cache thrashed by thousands of trees. Each glTF image
//! gets a box-filtered chain when it loads. Cut-out leaves keep their coverage: averaged alpha falls
//! below the cut-off level by level and distant crowns would go bald, so each level's alpha is scaled
//! until the same share of texels passes the cut-off as at full size.
use std::collections::BTreeSet;

use bevy::image::{ImageFilterMode, ImageSampler};
use bevy::prelude::*;
use bevy::tasks::ComputeTaskPool;

use super::fog_material::FoggedMaterial;

/// The v2 foliage's alpha cut-off.
const CUTOFF: f32 = 0.52;
/// Filtering between texels and levels softens alpha again at draw time, so reduced levels keep a
/// little more than the full-size coverage, or distant crowns still read thinner than near ones.
const COVERAGE_BOOST: f32 = 1.25;

pub struct MipsPlugin;

impl Plugin for MipsPlugin {
    fn build(&self, app: &mut App) {
        // Straight after the asset events of the frame an image arrives in, so it is uploaded once, with
        // its mips, before any material binds it.
        app.add_systems(PostUpdate, mip_model_textures.after(bevy::asset::AssetEventSystems));
    }
}

fn mip_model_textures(
    mut events: MessageReader<AssetEvent<Image>>,
    assets: Res<AssetServer>,
    mut images: ResMut<Assets<Image>>,
    mut standard: ResMut<Assets<StandardMaterial>>,
    mut fogged: ResMut<Assets<FoggedMaterial>>,
) {
    let started = std::time::Instant::now();
    // The base levels are moved out, reduced on every core, and moved back with their chains.
    let mut jobs = Vec::new();
    for event in events.read() {
        // A glTF that loads again (another label of the same file) puts the original single level back.
        let (AssetEvent::Added { id } | AssetEvent::Modified { id }) = event else { continue };
        let from_gltf = assets.get_path(*id).is_some_and(|path| {
            path.label().is_some() && path.path().extension().is_some_and(|ext| ext == "glb" || ext == "gltf")
        });
        let single = images.get(*id).is_some_and(|image| {
            image.texture_descriptor.mip_level_count == 1 && image.texture_descriptor.format.block_copy_size(None) == Some(4)
        });
        if from_gltf
            && single
            && let Some(mut image) = images.get_mut(*id)
            && let Some(base) = image.data.take()
        {
            jobs.push((*id, image.width() as usize, image.height() as usize, base));
        }
    }
    if jobs.is_empty() {
        return;
    }
    let chains = ComputeTaskPool::get().scope(|scope| {
        for (id, w, h, base) in jobs {
            scope.spawn(async move { (id, mip_chain(base, w, h)) });
        }
    });
    let mut mipped = BTreeSet::new();
    for (id, (chain, levels)) in chains {
        let Some(mut image) = images.get_mut(id) else { continue };
        image.data = Some(chain);
        image.texture_descriptor.mip_level_count = levels;
        // At 45° a roof is foreshortened; mips alone would blur it along the slope.
        if let ImageSampler::Descriptor(sampler) = &mut image.sampler
            && sampler.mag_filter == ImageFilterMode::Linear
            && sampler.min_filter == ImageFilterMode::Linear
            && sampler.mipmap_filter == ImageFilterMode::Linear
        {
            sampler.anisotropy_clamp = 4;
        }
        mipped.insert(id);
    }
    let spent = started.elapsed().as_secs_f32() * 1000.0;
    if spent > 8.0 {
        info!(target: "empire_client::render::mips", "mips: {} textures took {spent:.0} ms", mipped.len());
    }
    // A material binds its textures once: one that already used an image (a reload) is prepared again.
    let uses = |m: &StandardMaterial| textures(m).any(|t| mipped.contains(&t));
    let stale: Vec<_> = standard.iter().filter(|(_, m)| uses(m)).map(|(id, _)| id).collect();
    for id in stale {
        standard.get_mut(id);
    }
    let stale: Vec<_> = fogged.iter().filter(|(_, m)| uses(&m.base)).map(|(id, _)| id).collect();
    for id in stale {
        fogged.get_mut(id);
    }
}

fn textures(m: &StandardMaterial) -> impl Iterator<Item = AssetId<Image>> + '_ {
    [
        &m.base_color_texture,
        &m.normal_map_texture,
        &m.metallic_roughness_texture,
        &m.occlusion_texture,
        &m.emissive_texture,
    ]
    .into_iter()
    .flatten()
    .map(Handle::id)
}

/// The base level followed by every reduced level, and the number of levels.
pub(super) fn mip_chain(base: Vec<u8>, mut w: usize, mut h: usize) -> (Vec<u8>, u32) {
    let target = coverage(&base, 1.0);
    let cut_out = target > 0.0 && target < 1.0;
    let mut level = base.clone();
    let mut chain = base;
    let mut levels = 1;
    while w > 1 || h > 1 {
        let (nw, nh) = ((w / 2).max(1), (h / 2).max(1));
        let mut next = vec![0u8; nw * nh * 4];
        for y in 0..nh {
            for x in 0..nw {
                let texels = [(2 * x, 2 * y), (2 * x + 1, 2 * y), (2 * x, 2 * y + 1), (2 * x + 1, 2 * y + 1)]
                    .map(|(xx, yy)| (yy.min(h - 1) * w + xx.min(w - 1)) * 4);
                let alpha: u32 = texels.iter().map(|&t| u32::from(level[t + 3])).sum();
                let out = (y * nw + x) * 4;
                for c in 0..3 {
                    // Cut-out colour is averaged over the leaf alone: the clear texels around it are
                    // black, and mixing them in darkens every distant crown.
                    next[out + c] = if cut_out && alpha > 0 {
                        let sum: u32 = texels.iter().map(|&t| u32::from(level[t + c]) * u32::from(level[t + 3])).sum();
                        ((sum + alpha / 2) / alpha) as u8
                    } else {
                        let sum: u32 = texels.iter().map(|&t| u32::from(level[t + c])).sum();
                        ((sum + 2) / 4) as u8
                    };
                }
                next[out + 3] = ((alpha + 2) / 4) as u8;
            }
        }
        if cut_out {
            let scale = coverage_scale(&next, (target * COVERAGE_BOOST).min(1.0));
            for alpha in next.iter_mut().skip(3).step_by(4) {
                *alpha = (f32::from(*alpha) * scale).round().min(255.0) as u8;
            }
        }
        chain.extend_from_slice(&next);
        level = next;
        (w, h) = (nw, nh);
        levels += 1;
    }
    (chain, levels)
}

/// Share of texels whose alpha, multiplied by `scale`, passes the cut-off.
fn coverage(rgba: &[u8], scale: f32) -> f32 {
    let texels = rgba.len() / 4;
    let threshold = CUTOFF * 255.0 / scale;
    let passing = rgba.iter().skip(3).step_by(4).filter(|&&a| f32::from(a) >= threshold).count();
    passing as f32 / texels.max(1) as f32
}

/// The alpha scale at which a level's coverage matches `target`, by bisection.
fn coverage_scale(rgba: &[u8], target: f32) -> f32 {
    let (mut low, mut high) = (0.25f32, 8.0f32);
    for _ in 0..16 {
        let mid = (low + high) / 2.0;
        if coverage(rgba, mid) < target {
            low = mid;
        } else {
            high = mid;
        }
    }
    high
}

