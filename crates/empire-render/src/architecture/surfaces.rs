//! Small shared swatch book for the new woodwork. Local, metre-scaled projections
//! (including the slant of the rafters) keep a course the same size on any house.
//! The neutral relief modulates the local pigment rather than replacing its colour.
use crate::mips::mip_chain;
use bevy::asset::RenderAssetUsages;
use bevy::image::{ImageFilterMode, ImageSampler, ImageSamplerDescriptor};
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};

const PANEL: usize = 512;
const SIDE: usize = 2 * PANEL;

pub(super) struct Plane {
    u: Vec3,
    v: Vec3,
    offset: Vec2,
}

impl Plane {
    pub fn new(n: Vec3, points: &[[f32; 3]], pigment: [f32; 3]) -> Self {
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
        let scale = 0.464 / w.0.max(h.0).max(if thin { 1.28 } else { 2.68 });
        let offset = panel * 0.5 + Vec2::splat(0.25) - Vec2::new(w.1, h.1) * scale;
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
    let tooth = noise(x, y) * 0.147 + noise(x / 3, y / 3) * 0.084
        + noise(x / 8, y / 8) * 0.059;
    let pits = (noise(x/2,y/2) - 0.42).max(0.) * 2.17;
    let scuff = noise(x/22,y/16) * 0.064 + noise(x/10,y/23) * 0.062;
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
        (0, 0) => {
            let wave = (a as f32 * 0.083 + (b / 16) as f32).sin();
            let grain = (1.8 * b as f32 + wave * 1.6).sin();
            let fibre = (y as f32 * 1.21 + 3.1 * wave + noise(x / 19,y / 3)).sin();
            0.785 + grain * 0.064 + fibre * 0.058 + noise(a / 31, b / 2) * 0.119
                + noise(7, b / 16) * 0.16 + edge(b % 16)
        }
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
    let relief: Vec<_> = (0..SIDE * SIDE).map(|i| surface(i % SIDE, i / SIDE)).collect();
    let mut pigment = Vec::with_capacity(SIDE * SIDE * 4);
    let mut normals = Vec::with_capacity(SIDE * SIDE * 4);
    for (i, &value) in relief.iter().enumerate() {
        let l = (value * 255.).round() as u8;
        pigment.extend([l, l, l, 255]);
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
