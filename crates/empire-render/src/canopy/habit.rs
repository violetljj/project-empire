//! Branch habit is shared by mesh, never by entity. A few small static
//! meshes keep all alpha, depth, shadow and grove passes in agreement.
use super::{
    Crown,
    stand::{age, rank},
};
use bevy::{mesh::VertexAttributeValues, prelude::*};

#[derive(Component, Clone, Copy, Debug, PartialEq)]
pub(crate) struct Habit(pub usize);

impl Habit {
    pub fn at(at: IVec2) -> Self {
        let grove = age((at.y + 17, at.x - 39));
        let individual = rank((at.x + 211, -at.y));
        // Five cohorts with overlapping distributions. A clearing can
        // pick up light spring growth without painting a checkerboard.
        let t = 0.53 * grove + 0.47 * individual;
        Self([0.27, 0.42, 0.58, 0.73].partition_point(|&v| t > v))
    }
}

pub(super) fn make(species: &Crown, source: &Mesh) -> Vec<Mesh> {
    let fir = match species {
        Crown::Pine => true,
        Crown::Birch | Crown::Oak => false,
        _ => return vec![],
    };
    let Some(VertexAttributeValues::Float32x3(points)) = source.attribute(Mesh::ATTRIBUTE_POSITION)
    else {
        return vec![];
    };
    let Some(VertexAttributeValues::Float32x4(colours)) = source.attribute(Mesh::ATTRIBUTE_COLOR)
    else {
        return vec![];
    };
    let top = points.iter().map(|p| p[1]).fold(0., f32::max).max(0.1);
    (0..5)
        .map(|k| {
            let mut mesh = source.clone();
            let phase = k as f32 * 2.4;
            let (a, b) = phase.sin_cos();
            // A flush belongs to a branch and a neighbouring cohort, not
            // a per-pixel stain. Let a few sun-facing deciduous crowns turn
            // amber. Retain blue-green needles and a cool understory.
            let (cool, fresh, amber) = match species {
                Crown::Pine => (
                    Vec3::new(0.48, 0.79, 1.20),
                    Vec3::new(1.10, 1.15, 0.87),
                    Vec3::ZERO,
                ),
                Crown::Birch => (
                    Vec3::new(0.57, 0.89, 0.96),
                    Vec3::new(1.67, 1.21, 0.72),
                    Vec3::new(3.26, 0.96, 0.34),
                ),
                _ => (
                    Vec3::new(0.45, 0.77, 0.92),
                    Vec3::new(1.41, 1.17, 0.69),
                    Vec3::new(3.04, 0.84, 0.31),
                ),
            };
            let tint = cool.lerp(fresh, k as f32 * 0.25);
            let turn = match (fir, k) {
                (false, 4) => 1.,
                (false, 3) => 0.34,
                _ => 0.,
            };
            let mut xyz = Vec::with_capacity(points.len());
            let mut rgb = Vec::with_capacity(points.len());
            for (&point, &colour) in points.iter().zip(colours) {
                let mut p = Vec3::from(point);
                let h = p.y / top;
                let r = p.xz().length();
                let side = p.x * a + p.z * b;
                let lobe = (3.4 * side + phase + 1.2 * p.y).sin();
                let fan = (p.z * a * 2.9 - p.x * b * 2.9 + phase).cos();
                let tier = (p.y * 10.3 + phase + side * 0.8).sin();
                let branch = 0.53 * lobe + 0.47 * fan;
                // Keep the core attached to the wood. Bend only the sprays;
                // a pine reads as shelves, an oak as several rounded masses.
                let weight = (r * 1.38).min(1.);
                let lift = if fir {
                    tier * 0.061 + 0.067 * branch
                } else {
                    0.155 * branch + 0.047 * side
                };
                let extension =
                    1. + weight * (0.105 * branch + 0.086 * side.clamp(-1., 1.) - 0.047);
                p.x = p.x * extension + 0.115 * a * h * h;
                p.z = p.z * extension + 0.115 * b * h * h;
                p.y += weight * lift;
                xyz.push(p.to_array());
                let core = (0.52 * r + 0.55 * h - 0.24).clamp(0., 1.);
                let flush = (0.57 * branch + 0.27 * tier + 0.67 * h).clamp(0., 1.);
                let light = (0.48 + 0.49 * core) * (0.78 + 0.51 * flush);
                let edge = Vec3::new(1.43, 1.13, 0.82);
                let young = tint.lerp(edge, 0.34 * flush * flush);
                let pigment = young.lerp(amber, turn * (0.23 + 0.77 * flush));
                rgb.push(
                    (Vec4::from(colour).truncate() * pigment * light)
                        .extend(colour[3])
                        .to_array(),
                );
            }
            mesh.insert_attribute(Mesh::ATTRIBUTE_POSITION, xyz);
            mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, rgb);
            mesh
        })
        .collect()
}

#[test]
fn stands_blend_cohorts_without_changing_when_rows_are_reordered() {
    let mut counts = [0; 5];
    for x in 0..40 {
        for z in 0..40 {
            let h = Habit::at(IVec2::new(x, z));
            counts[h.0] += 1;
        }
    }
    assert!(counts.iter().all(|&n| n > 40), "{counts:?}");
}
