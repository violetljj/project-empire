use super::Cut;
use crate::architecture::Kit;
use bevy::mesh::{Indices, PrimitiveTopology, VertexAttributeValues};
use bevy::prelude::*;

const HEAD: f32 = 2.04;
const HEIGHT: f32 = 1.04;
const COLS: usize = 18;
const ROWS: usize = 10;

pub(super) fn staff() -> Mesh {
    let mut kit = Kit::default();
    let bronze = [0.29, 0.122, 0.025];
    let brass = [0.94, 0.52, 0.118];
    let iron = [0.065, 0.052, 0.043];
    let walnut = [0.155, 0.055, 0.017];
    // A sheathed socket, not an area of effect. A short buried skirt
    // reaches into pitched soil and the joints between two bridge bays.
    for (y, bottom, top, h, tint) in [
        (-0.115, 0.176, 0.176, 0.173, iron),
        (0.058, 0.18, 0.138, 0.04, bronze),
        (0.098, 0.13, 0.081, 0.12, iron),
        (0.218, 0.086, 0.076, 0.036, brass),
        (0.254, 0.051, 0.037, HEAD - 0.22, walnut),
        (0.36, 0.061, 0.06, 0.04, bronze),
        (HEAD - HEIGHT - 0.04, 0.055, 0.063, 0.075, brass),
        (HEAD - 0.038, 0.061, 0.069, 0.075, brass),
        (HEAD + 0.037, 0.053, 0.044, 0.054, bronze),
        (HEAD + 0.091, 0.044, 0.10, 0.065, brass),
        (HEAD + 0.156, 0.10, 0.002, 0.187, brass),
    ] {
        kit.drum([0., y, 0.], bottom, top, h, 8, tint);
    }
    // Three gilt nails secure the leather lashing to the pole.
    for y in [HEAD - 0.14, HEAD - 0.52, HEAD - 0.90] {
        kit.drum([0., y, 0.], 0.05, 0.05, 0.041, 8, bronze);
        kit.beam([0., y + 0.02, 0.039], [0., y + 0.02, 0.063], 0.035, 0.035, brass);
    }
    kit.finish()
}

fn point(cut: Cut, u: f32, v: f32, t: f32) -> Vec3 {
    let pennon = cut == Cut::Pennon;
    let war = cut == Cut::War;
    // The device lies on the broad, uncut part of the field. Only the
    // last third pulls back into the V of the swallowtail.
    let notch = (1. - (2. * v - 1.).abs()) * (3. * u - 2.).max(0.);
    let length = if pennon { 1.57 * u } else { 1.46 * u - 0.345 * notch };
    let drop = if pennon { (v - 0.5) * (0.80 - 0.75 * u) + 0.43 } else { v };
    // A wave arrives at the notch before the two tips. Driving all three
    // with the same UV would fold the short triangles back through the silk.
    let reach = length / if pennon { 1.57 } else { 1.46 };
    let beat = if war { 6.7 } else { 4.15 };
    let gust = (t * 1.28 + 0.3).sin();
    let phase = reach * 8.6 - beat * t + 0.68 * v + 0.44 * gust;
    let (wave, slope) = phase.sin_cos();
    let ripple = (1.91 * phase - 0.9 * v + 1.2).sin();
    let fullness = if war { 0.145 } else { 0.098 };
    let fold = reach * (fullness + 0.022 * gust) * (wave + 0.26 * ripple);
    // Shorten the projected length as a fold takes up slack. The lower
    // edge lags behind the head; neither fastening translates in the wind.
    Vec3::new(
        0.018 + length - reach * (0.026 * wave.abs() + 0.015 * gust),
        HEAD - HEIGHT * drop - reach * (0.115 - 0.047 * slope + 0.016 * ripple),
        0.085 * length + fold + 0.046 * reach * (v * 4.4).sin(),
    )
}

pub(super) fn cloth(cut: Cut, now: f32) -> Mesh {
    let mut indices = Vec::with_capacity(COLS * ROWS * 6);
    let mut uv = Vec::new();
    for y in 0..=ROWS {
        for x in 0..=COLS {
            let a = uv.len() as u32;
            let b = a + COLS as u32 + 1;
            uv.push([x as f32 / COLS as f32, y as f32 / ROWS as f32]);
            if x < COLS && y < ROWS {
                indices.extend([a, b, a + 1, a + 1, b, b + 1]);
            }
        }
    }
    let mut mesh = Mesh::new(PrimitiveTopology::TriangleList, default())
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, vec![[0_f32; 3]; uv.len()])
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, uv)
        .with_inserted_indices(Indices::U32(indices));
    billow(&mut mesh, cut, now);
    mesh
}

pub(super) fn billow(mesh: &mut Mesh, cut: Cut, now: f32) {
    if let Some(VertexAttributeValues::Float32x3(positions)) = mesh.attribute_mut(Mesh::ATTRIBUTE_POSITION) {
        for (i, p) in positions.iter_mut().enumerate() {
            let u = (i % (COLS + 1)) as f32 / COLS as f32;
            let v = (i / (COLS + 1)) as f32 / ROWS as f32;
            *p = point(cut, u, v, now).to_array();
        }
        mesh.compute_area_weighted_normals();
    }
}

#[test]
fn cloth_keeps_its_hoist_and_never_turns_inside_out() {
    for cut in [Cut::Fork, Cut::War, Cut::Pennon] {
        let mut mesh = cloth(cut, 0.);
        let mut last = Vec3::ZERO;
        let indices = mesh.indices().unwrap().iter().collect::<Vec<_>>();
        for step in 0..120 {
            let t = step as f32 * 0.095;
            billow(&mut mesh, cut, t);
            let ps = mesh.attribute(Mesh::ATTRIBUTE_POSITION).unwrap().as_float3().unwrap();
            for (i, row) in ps.chunks_exact(COLS + 1).enumerate() {
                assert_eq!(row[0], point(cut, 0., i as f32 / ROWS as f32, 0.).to_array());
            }
            for tri in indices.chunks_exact(3) {
                let [a, b, c] = [tri[0], tri[1], tri[2]].map(|i| Vec3::from(ps[i]));
                assert!((b - a).cross(c - a).z > 0.);
            }
            let tip = Vec3::from(ps[COLS]);
            assert_ne!(last, tip);
            last = tip;
        }
    }
}
