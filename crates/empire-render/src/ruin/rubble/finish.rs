//! A small shared plate of charred surfaces, in linear light. The broken
//! stone, ripped fibres, fired clay and soil live on one material. Keep
//! the last mip at one texel per swatch rather than blending all four.
use bevy::asset::RenderAssetUsages;
use bevy::image::{ImageSampler, ImageSamplerDescriptor};
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};

pub(super) const STONE: Vec2 = Vec2::ZERO;
pub(super) const GRAIN: Vec2 = Vec2::X;
pub(super) const MUD: Vec2 = Vec2::Y;
pub(super) const ASH: Vec2 = Vec2::ONE;

pub(super) fn uv(swatch: Vec2, p: Vec2) -> [f32; 2] {
    ((swatch + p * 0.91 + 0.045) * 0.5).to_array()
}

fn hash(x: u32, y: u32) -> f32 {
    let v = x.wrapping_mul(0x9e3779b9) ^ y.wrapping_mul(0xbc521ed9);
    let bits = (v ^ (v >> 15)).wrapping_mul(0x7feb352d);
    (bits >> 8) as f32 / 16_777_216.
}

fn noise(x: f32, y: f32) -> f32 {
    let (i, j) = (x as u32, y as u32);
    let row = |k| hash(i, k).lerp(hash(i + 1, k), x.fract());
    row(j).lerp(row(j + 1), y.fract())
}

fn sample(x: u32, y: u32) -> Vec4 {
    let (u, v) = ((x % 64) as f32 / 64., (y % 64) as f32 / 64.);
    let grit = hash(x, y);
    let dirt = noise(u * 5.7 + 1.4, v * 4.6);
    let pocks = noise(u * 22., v * 23.);
    let mottled = (0.21 + 0.58 * dirt + 0.42 * pocks) * (0.48 + 0.73 * grit);
    let grey = Vec3::new(0.93, 0.97, 1.) * mottled;
    let mud = Vec3::new(0.59, 0.42, 0.28) * mottled;
    match (x / 64, y / 64) {
        (0, 0) => {
            let split = u - 0.31 - v * 0.26 + (dirt - 0.57) * 0.34 + (pocks - 0.5) * 0.083;
            let fork = v - 0.67 + split.abs() * 0.57 + (pocks - 0.5) * 0.13;
            let seam = split.abs().min(fork.abs() + (0.26 - u).max(0.));
            let darkness = 0.09 + 0.91 * ((seam - 0.008) * 34.).clamp(0., 1.);
            let rim = 0.31 * (1. - (seam - 0.046).abs() * 58.).max(0.);
            (grey.lerp(mud, pocks * dirt) * darkness + rim).extend(1.)
        }
        (1, 0) => {
            let fibre = u * 19. + 0.39 * noise(3. * u + 2., v * 4.) + 0.15 * pocks;
            let black = noise(fibre, v * 3.5);
            let split = (fibre.fract() - 0.5).abs();
            let bark = (0.12 + 0.94 * black) * (0.2 + 0.8 * (split * 5.).min(1.));
            let peel = (black * 6. - 4.5).clamp(0., 1.) * grit;
            (grey * bark + Vec3::new(1., 0.67, 0.41) * peel).extend(1.)
        }
        (0, 1) => {
            let soot = ((dirt - 0.18) * 1.8 + 0.39 * (grit - 0.45)).clamp(0.07, 1.);
            (grey.lerp(mud, pocks) * soot).extend(1.)
        }
        _ => {
            let soot = (1.18 - (0.51 - dirt).abs() * 0.38 - pocks * 0.17 - grit * 0.22).min(1.);
            (grey * (0.6 + dirt)).extend(soot)
        }
    }
}

pub(super) fn atlas() -> Image {
    let mut bytes = Vec::with_capacity(88_000);
    for y in 0..128 {
        for x in 0..128 {
            bytes.extend(sample(x, y).to_array().map(|c| (c * 255.) as u8));
        }
    }
    let (mut bytes, levels) = crate::mips::mip_chain(bytes, 128, 128);
    bytes.truncate(bytes.len() - 4);
    let mut image = Image::new_uninit(
        Extent3d { width: 128, height: 128, depth_or_array_layers: 1 },
        TextureDimension::D2,
        TextureFormat::Rgba8Unorm,
        RenderAssetUsages::RENDER_WORLD,
    );
    image.data = Some(bytes);
    image.texture_descriptor.mip_level_count = levels - 1;
    image.sampler = ImageSampler::Descriptor(ImageSamplerDescriptor::linear());
    image
}
