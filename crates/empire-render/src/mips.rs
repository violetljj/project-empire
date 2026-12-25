//! Model textures arrive from glTF as PNGs with one level, though their samplers ask for trilinear
//! filtering. Without mips a roof or a crown a few pixels across picks texels at random: coloured grain
//! that crawls when the camera moves, and a texture cache thrashed by thousands of trees. Each glTF image
//! gets a box-filtered chain when it loads. Cut-out leaves keep their coverage: averaged alpha falls
//! below the cut-off level by level and distant crowns would go bald, so each level's alpha is scaled
//! until the same share of texels passes the cut-off as at full size.
use std::collections::BTreeSet;

use bevy::asset::{AssetPath, RenderAssetUsages};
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
        // This event already schedules extraction after PostUpdate. A tracked edit would request
        // another upload next frame, after Bevy has moved the pixel buffer to the renderer.
        if let Some(path) = assets.get_path(*id)
            && let Some(image) = images.get_mut_untracked(*id)
            && let Some(base) = take_base_level(&path, image)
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
        let Some(image) = images.get_mut_untracked(id) else { continue };
        install_chain(image, chain, levels);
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

/// Only immutable model textures can relinquish their pixels. The mapped loader can produce either
/// a labeled glTF image (embedded PNG or KTX2) or a shared external atlas. A reload supplies new bytes.
fn take_base_level(path: &AssetPath<'_>, image: &mut Image) -> Option<Vec<u8>> {
    image.data.as_ref()?;
    let file = path.path();
    let embedded = path.label().is_some() && file.extension().is_some_and(|ext| ext == "glb" || ext == "gltf");
    let shared = file.starts_with("textures/v2") && file.extension().is_some_and(|ext| ext == "ktx2");
    // These external glTF pages are shared by the whole street. Move the
    // original bytes to extraction instead of cloning and retaining a CPU
    // copy. Do not synthesize mips or change samplers on this path.
    let street = path.label().is_none()
        && file.parent() == Some(std::path::Path::new("patina/assets/models"))
        && matches!(
            file.file_name().and_then(|name| name.to_str()),
            Some("oak-and-stone.png" | "relief.png" | "weather.png" | "botany.png")
        );
    if (street || shared || (embedded && file.starts_with("models/v2")))
        && image.asset_usage.contains(RenderAssetUsages::RENDER_WORLD)
    {
        image.asset_usage = RenderAssetUsages::RENDER_WORLD;
    }
    if embedded && image.texture_descriptor.mip_level_count == 1 && image.texture_descriptor.format.block_copy_size(None) == Some(4) {
        return image.data.take();
    }
    None
}

fn install_chain(image: &mut Image, chain: Vec<u8>, levels: u32) {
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
    let mut chain = base;
    let mut offset = 0;
    let mut levels = 1;
    while w > 1 || h > 1 {
        let level = &chain[offset..];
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
        offset = chain.len();
        chain.extend_from_slice(&next);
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

#[cfg(test)]
mod tests {
    use super::*;
    use bevy::render::{
        render_asset::RenderAsset,
        render_resource::{Extent3d, TextureDimension, TextureFormat},
        texture::GpuImage,
    };

    #[test]
    fn png_fallback_keeps_cutout_mips_on_load_and_replacement() {
        let path = AssetPath::parse("models/v2/tree.glb#Texture2");
        let mut images = Assets::<Image>::default();
        let handle = images.reserve_handle();
        for green in [96, 144] {
            let pixels = [10, green, 30, 255, 0, 0, 0, 0].repeat(8);
            let mut image = Image::new(
                Extent3d { width: 4, height: 4, depth_or_array_layers: 1 },
                TextureDimension::D2, pixels.clone(), TextureFormat::Rgba8UnormSrgb, RenderAssetUsages::default(),
            );
            image.sampler = ImageSampler::linear();
            images.insert(handle.id(), image).unwrap();
            let image = images.get_mut_untracked(&handle).unwrap();
            let base = take_base_level(&path, image).unwrap();
            // Two events for the same handle in one frame must not start two jobs.
            assert!(take_base_level(&path, image).is_none());
            let (chain, levels) = mip_chain(base, 4, 4);
            install_chain(image, chain, levels);
            assert_eq!(image.asset_usage, RenderAssetUsages::RENDER_WORLD);
            let uploaded = GpuImage::take_gpu_data(image, None).unwrap();
            let mut expected = pixels;
            expected.extend([10, green, 30, 133].repeat(5));
            assert_eq!(uploaded.data.unwrap(), expected);
            assert_eq!(uploaded.texture_descriptor.mip_level_count, 3);
            assert!(matches!(uploaded.sampler, ImageSampler::Descriptor(s) if s.anisotropy_clamp == 4));
            assert!(images.get(&handle).unwrap().data.is_none());
        }
    }

    #[test]
    fn shared_and_embedded_bc_keep_their_authored_levels_and_sampler() {
        for path in ["textures/v2/atlas.ktx2", "models/v2/tree.glb#Texture1"] {
            let mut image = Image::new_uninit(
                Extent3d { width: 4, height: 4, depth_or_array_layers: 1 },
                TextureDimension::D2, TextureFormat::Bc7RgbaUnormSrgb, RenderAssetUsages::default(),
            );
            image.texture_descriptor.mip_level_count = 3;
            image.data = Some(vec![42; 48]);
            image.sampler = ImageSampler::nearest();
            assert!(take_base_level(&AssetPath::parse(path), &mut image).is_none());
            assert_eq!(image.asset_usage, RenderAssetUsages::RENDER_WORLD);
            let uploaded = GpuImage::take_gpu_data(&mut image, None).unwrap();
            assert_eq!(uploaded.data.unwrap(), vec![42; 48]);
            assert_eq!(uploaded.texture_descriptor.mip_level_count, 3);
            assert_eq!(uploaded.sampler, ImageSampler::nearest());
        }
    }

    #[test]
    fn street_pages_transfer_pixels_once_per_load_without_filter_changes() {
        for name in ["oak-and-stone", "relief", "weather", "botany"] {
            let uri = format!("patina/assets/models/{name}.png");
            let path = AssetPath::parse(&uri);
            let mut image = Image { sampler: ImageSampler::linear(), ..default() };
            for value in [23, 71] {
                let pixels = vec![value; 4];
                image.data = Some(pixels.clone());
                image.asset_usage = RenderAssetUsages::default();
                assert!(take_base_level(&path, &mut image).is_none());
                assert_eq!(image.asset_usage, RenderAssetUsages::RENDER_WORLD);
                let upload = GpuImage::take_gpu_data(&mut image, None).unwrap();
                assert_eq!(upload.data.as_ref(), Some(&pixels));
                assert_eq!(upload.texture_descriptor.mip_level_count, 1);
                assert_eq!(upload.sampler, ImageSampler::linear());
                assert!(image.data.is_none());
            }
        }
    }

    #[test]
    fn other_images_keep_their_cpu_usage() {
        for path in [
            "materials/grass/basecolor.ktx2", "textures/v2/edit.png", "models/v2/tree.glb",
            "patina/assets/models/edit.png", "other/relief.png",
        ] {
            let mut image = Image::default();
            assert!(take_base_level(&AssetPath::parse(path), &mut image).is_none());
            assert_eq!(image.asset_usage, RenderAssetUsages::default());
            assert!(image.data.is_some());
        }
        let mut cpu = Image { asset_usage: RenderAssetUsages::MAIN_WORLD, ..default() };
        assert!(take_base_level(&AssetPath::parse("textures/v2/atlas.ktx2"), &mut cpu).is_none());
        assert_eq!(cpu.asset_usage, RenderAssetUsages::MAIN_WORLD);
    }
}
