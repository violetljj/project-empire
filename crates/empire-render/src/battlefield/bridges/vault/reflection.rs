//! A translucent falloff on the water plane. Let the river shader's moving
//! highlights show through; only the pier noses and abutments hold deep shade.
use super::{PAVING, Vault, WIDTH, courses::Profile};
use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;

pub(super) fn wash(vault: &Vault, profile: Profile) -> Mesh {
    let y = PAVING + (vault.level + 0.008 - vault.crest) / vault.vertical;
    let across = WIDTH / vault.width;
    let mut points = Vec::new();
    let mut colours = Vec::new();
    let mut indices = Vec::new();
    const ROWS: u32 = 6;
    for side in [-1.0, 1.0] {
        for i in -24..=24 {
            let x = i as f32 * 0.050;
            let end = ((1.2 - x.abs()) * 6.0).clamp(0.0, 1.0);
            let (pier, centre, radius) = if profile.crown == 0.0 {
                (0.0, 0.611, 0.506)
            } else if x.abs() < 0.443 {
                (0.443, 0.0, 0.386)
            } else {
                (0.443, 0.785, 0.284)
            };
            let nose = (1.0 - (x.abs() - pier).abs() / 0.125).max(0.0);
            let arch = (1.0 - ((x.abs() - centre) / radius).powi(2)).max(0.0);
            let stone = 1.0 - arch;
            let edge = 0.41 + 0.08 * nose;
            let riffle = (x * 51.0 + side).sin() * 0.045 + (x * 17.0).sin() * 0.061;
            let tail = across * (0.51 + 0.61 * stone + riffle);
            let base = points.len() as u32;
            for (r, opacity) in [
                (0.0, 0.89),
                (0.26, 0.84),
                (0.369, 0.73 + 0.10 * stone),
                (edge, 0.44 + 0.40 * stone),
                (edge + 0.36 * tail, 0.13 + 0.28 * stone),
                (edge + tail, 0.0),
            ] {
                points.push([x, y, side * r]);
                colours.push([0.0017, 0.0055, 0.0078, opacity * end]);
            }
            if i > -24 {
                for j in 0..ROWS - 1 {
                    let a = base - ROWS + j;
                    let b = base + j;
                    let mut faces = [a, a + 1, b, b, a + 1, b + 1];
                    if side < 0.0 {
                        faces.reverse();
                    }
                    indices.extend(faces);
                }
            }
        }
    }
    Mesh::new(
        PrimitiveTopology::TriangleList,
        RenderAssetUsages::RENDER_WORLD,
    )
    .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, vec![[0., 1., 0.]; points.len()])
    .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, points)
    .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, colours)
    .with_inserted_indices(Indices::U32(indices))
}
