//! Small shared swatch book for the new woodwork. Local, metre-scaled projections
//! (including the slant of the rafters) keep a course the same size on any house.
//! The neutral relief modulates the local pigment rather than replacing its colour.
use crate::mips::mip_chain;
use bevy::asset::RenderAssetUsages;
use bevy::image::{ImageFilterMode, ImageSampler, ImageSamplerDescriptor};
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};

mod weathering;

const PANEL: usize = 512;
const SIDE: usize = 2 * PANEL;

pub(crate) fn bark_uv(along: f32, turn: f32) -> [f32; 2] {
    [(0.5 + 0.023) + along * 0.454, weathering::girth(turn) / SIDE as f32]
}

pub(super) struct Plane {
    u: Vec3,
    v: Vec3,
    offset: Vec2,
}

impl Plane {
    pub fn new(n: Vec3, points: &[[f32; 3]], pigment: [f32; 3], hewn: bool) -> Self {
        let (mut u, mut v) = if n.y.abs() > 0.995 {
            (Vec3::X, n.cross(Vec3::X).normalize())
        } else {
            let u = Vec3::Y.cross(n).normalize();
            (u, n.cross(u))
        };
        let extent = |axis: Vec3| {
            let (mut low, mut high) = (f32::INFINITY, f32::NEG_INFINITY);
            for &p in points {
                let d = axis.dot(Vec3::from(p));
                low = low.min(d);
                high = high.max(d);
            }
            (high - low, (low + high) * 0.5)
        };
        let (mut w, mut h) = (extent(u), extent(v));
        if hewn {
            // A bevel used to turn into a wooden plank, and a sloped voussoir
            // into roof tiles. Stay on unbonded relief even round the back.
            // Shift the sample within its spare margin on successive blocks.
            if w.0 < h.0 {
                (u, v) = (v, -u);
                (w, h) = (h, (w.0, -w.1));
            }
            let stripe = weathering::HEIGHT as f32 / SIDE as f32;
            let half = Vec2::new(0.229, stripe * 0.5 - 0.016);
            let scale = (half.x / w.0.max(1.56)).min(half.y / h.0.max(0.50)) * 2.;
            let phase = Vec2::new(7.4 * w.1 + 2.9 * h.1, 9.2 * h.1 - 8.1 * w.1);
            let spare = half - Vec2::new(w.0, h.0) * (scale * 0.5);
            let offset =
                Vec2::new(0.25, 0.5 + stripe * 0.5) + phase.map(f32::sin) * spare - Vec2::new(w.1, h.1) * scale;
            return Self { u: u * scale, v: v * scale, offset };
        }
        let [red, green, blue] = pigment;
        let thin = w.0.min(h.0) < 0.124;
        let panel = if thin || (red > green * 1.4 && blue < 0.09 && red < 0.25) {
            if w.0 < h.0 {
                (u, v) = (v, -u);
                (w, h) = (h, (w.0, -w.1));
            }
            Vec2::ZERO // along the grain
        } else if n.y.abs() > 0.26 && n.y.abs() < 0.98 && green < 0.27 && red < 0.49 {
            Vec2::X // staggered roof courses
        } else if green > 0.285 || (red > green * 1.25 && green > 0.16) {
            Vec2::ONE // limewash, pressed earth and canvas
        } else {
            Vec2::Y // coursed stone
        };
        // Keep an eight texel guard to avoid sampling the adjacent panel at a distance.
        // Small carvings used to hit the same four texels at the centre
        // of a two-metre board. Use a finer projection on inlays and cloth.
        let mut scale = 0.464 / w.0.max(h.0).max(if thin { 1.28 } else { 2.68 });
        let mut centre = panel * 0.5 + Vec2::splat(0.25);
        // The top seven rows of the roof and masonry panels carry bark
        // and weathered lime. Retain tile pitch by moving the window down;
        // change scale only when a tall cut cannot fit the remaining rows.
        if panel == Vec2::X || panel == Vec2::Y {
            let stripe = weathering::HEIGHT as f32 / SIDE as f32;
            centre.y += stripe * 0.5;
            scale = scale.min((0.464 - stripe) / h.0.max(0.01));
        }
        // Take neighbouring boards from different parts of the cut. Use
        // only spare texels so the grain cannot cross the atlas guard.
        if panel == Vec2::ZERO {
            let spare = Vec2::splat(0.226) - Vec2::new(w.0, h.0) * (0.5 * scale);
            let p = Vec3::from(points[0]);
            let phase = Vec2::new(p.dot(Vec3::new(4.9, 6.2, 9.7)), p.dot(Vec3::new(9.8, 14.2, 3.6)));
            centre += spare.max(Vec2::ZERO) * phase.map(f32::sin);
        }
        let offset = centre - Vec2::new(w.1, h.1) * scale;
        Self { u: u * scale, v: v * scale, offset }
    }
    pub fn uv(&self, pos: [f32; 3]) -> [f32; 2] {
        let p = Vec3::from(pos);
        (self.offset + Vec2::new(self.u.dot(p), self.v.dot(p))).to_array()
    }
    pub fn tangent(&self) -> [f32; 4] {
        self.u.normalize().extend(1.).to_array()
    }
}

fn noise(x: usize, y: usize) -> f32 {
    let a = (x as u32).wrapping_mul(0x9e37_79b9) ^ (y as u32).wrapping_mul(0x85eb_ca6b);
    let h = (a ^ (a >> 15)).wrapping_mul(0x2c1b_3c6d);
    ((h ^ (h >> 12)) & 65535) as f32 / 65535. - 0.5
}

fn surface(x: usize, y: usize) -> f32 {
    let (a, b) = ((x % PANEL) / 2, (y % PANEL) / 2);
    let tooth = noise(x, y) * 0.147 + noise(x / 3, y / 3) * 0.084 + noise(x / 8, y / 8) * 0.059;
    let pits = (noise(x / 2, y / 2) - 0.42).max(0.) * 2.17;
    let scuff = noise(x / 22, y / 16) * 0.064 + noise(x / 10, y / 23) * 0.062;
    let edge = |i: usize| {
        if i == 0 {
            -0.28
        } else if i == 1 {
            0.092
        } else {
            0.
        }
    };
    let colour = match (x / PANEL, y / PANEL) {
        (1, 0) => {
            let row = b / 14;
            let joint = a + 8 * (row % 2);
            let sweep = 0.10 * (b % 14) as f32 / 14.;
            0.78 + sweep + noise(joint / 16, row) * 0.105 + edge(b % 14) + 0.49 * edge(joint % 16)
        }
        (0, 1) => {
            let row = b / 17;
            let joint = a + (row * 19) % 37;
            0.79 + noise(joint / 37, row) * 0.19 - pits + 0.66 * edge(b % 17) + 0.56 * edge(joint % 37)
        }
        _ => 0.80 + noise(a / 2, b / 11) * 0.074 + noise(a / 11, b / 2) * 0.065 - pits,
    };
    (colour + tooth + scuff).clamp(0.21, 1.)
}

fn image(bytes: Vec<u8>) -> Image {
    let (data, levels) = mip_chain(bytes, SIDE, SIDE);
    let mut image = Image::new_uninit(
        Extent3d { width: SIDE as u32, height: SIDE as u32, depth_or_array_layers: 1 },
        TextureDimension::D2,
        TextureFormat::Rgba8Unorm,
        RenderAssetUsages::RENDER_WORLD,
    );
    image.data = Some(data);
    image.texture_descriptor.mip_level_count = levels;
    image.sampler = ImageSampler::Descriptor(ImageSamplerDescriptor {
        min_filter: ImageFilterMode::Linear,
        mag_filter: ImageFilterMode::Linear,
        mipmap_filter: ImageFilterMode::Linear,
        anisotropy_clamp: 4,
        ..default()
    });
    image
}

pub(crate) fn material(images: &mut Assets<Image>) -> StandardMaterial {
    let mut relief = Vec::with_capacity(SIDE * SIDE);
    let mut pigment = Vec::with_capacity(SIDE * SIDE * 4);
    let mut normals = Vec::with_capacity(SIDE * SIDE * 4);
    for y in 0..SIDE {
        for x in 0..SIDE {
            let patch = if x < PANEL && y < PANEL {
                weathering::heartwood(x, y)
            } else if x >= PANEL && y < weathering::HEIGHT {
                weathering::cedar(x - PANEL, y)
            } else if x < PANEL && (PANEL..PANEL + weathering::HEIGHT).contains(&y) {
                weathering::lime(x, y - PANEL)
            } else {
                let height = surface(x, y);
                weathering::Cut { colour: Vec3::splat(height), height }
            };
            relief.push(patch.height);
            pigment.extend((patch.colour * 255.).round().to_array().map(|v| v as u8));
            pigment.push(255);
        }
    }
    for i in 0..relief.len() {
        let slope = |d: usize| relief[(i + SIDE * SIDE - d) % (SIDE * SIDE)] - relief[(i + d) % (SIDE * SIDE)];
        let n = Vec3::new(slope(1), slope(SIDE), 1.04).normalize() * 0.5 + Vec3::splat(0.5);
        normals.extend((n * 255.).round().as_uvec3().to_array().map(|v| v as u8));
        normals.push(255);
    }
    StandardMaterial {
        base_color: Color::linear_rgb(1.19, 1.19, 1.19),
        base_color_texture: Some(images.add(image(pigment))),
        normal_map_texture: Some(images.add(image(normals))),
        perceptual_roughness: 0.83,
        reflectance: 0.36,
        double_sided: true,
        cull_mode: None,
        ..default()
    }
}
