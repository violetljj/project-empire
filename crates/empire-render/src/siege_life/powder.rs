//! A single shared opacity field and two billowing, depth-tested cards.
//! Billows are cut out by the continuous extinction field, not geometry.
use bevy::{
    asset::RenderAssetUsages,
    mesh::{Indices, PrimitiveTopology},
    prelude::*,
    render::render_resource::{Extent3d, TextureDimension, TextureFormat},
};
use std::f32::consts::TAU;

fn mist(mut p: Vec2) -> f32 {
    let mut n = 0.;
    for weight in [0.48, 0.29, 0.15, 0.08] {
        n += weight * (p.x + p.y.sin()).sin() * (p.y - p.x.cos()).cos();
        p = Vec2::new(1.84 * p.x + p.y, 1.84 * p.y - p.x) + Vec2::new(3.2, 1.1);
    }
    n
}

pub(super) fn plume() -> Image {
    const RES: u32 = 128;
    let mut bytes = Vec::with_capacity((RES * RES * 4) as usize);
    for y in 0..RES {
        for x in 0..RES {
            let p = Vec2::new(x as f32, y as f32) * (2. / (RES - 1) as f32) - Vec2::ONE;
            let swirl = mist(p * 9. + Vec2::new(0.7, -1.5));
            let a = (1. - p.length_squared()).max(0.).powf(2.4);
            let v = (224. + swirl * 58.) as u8;
            bytes.extend([v, v, v, (a * (207. + 198. * swirl)) as u8]);
        }
    }
    Image::new(
        Extent3d {
            width: RES,
            height: RES,
            depth_or_array_layers: 1,
        },
        TextureDimension::D2,
        bytes,
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::default(),
    )
}

pub(super) fn cloud(flame: bool) -> Mesh {
    let mut positions = Vec::new();
    let mut colours = Vec::new();
    let mut uvs = Vec::new();
    let mut faces = Vec::new();
    for i in 0..13_u32 {
        let a = i as f32 * TAU * 0.382;
        let (s, c) = a.sin_cos();
        let radius = (i as f32 / 12.).sqrt();
        let mut center = Vec3::new(c * 0.168, s * 0.138, i as f32 * 0.002) * radius;
        let mut r = 0.216 - radius * 0.098 + 0.026 * (a * 5.7).sin();
        let tint = if flame {
            center *= 1.34;
            r *= 1.5;
            [
                3.5,
                1.92 - 1.54 * radius,
                0.045 + 1.04 * (1. - radius).powi(2),
                1. - radius * 0.53,
            ]
        } else {
            let l = 0.48 + center.y * 0.9 + radius * 0.21;
            [l, l * 0.958, l * 0.879, 1. - radius * 0.46]
        };
        for uv in [Vec2::ZERO, Vec2::X, Vec2::ONE, Vec2::Y] {
            let local = Vec2::new(c, s).rotate(2. * uv - Vec2::ONE) * r;
            positions.push((center + local.extend(0.)).to_array());
            colours.push(tint);
            uvs.push(uv.to_array());
        }
        let j = i * 4;
        faces.extend([j, j + 1, j + 2, j, j + 2, j + 3]);
    }
    Mesh::new(
        PrimitiveTopology::TriangleList,
        RenderAssetUsages::RENDER_WORLD,
    )
    .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, vec![[0., 0., 1.]; positions.len()])
    .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, positions)
    .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, uvs)
    .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, colours)
    .with_inserted_indices(Indices::U32(faces))
}
