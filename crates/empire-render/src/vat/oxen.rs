//! Four lower limbs of the two long, five-beat cart bakes. Use skin
//! membership, not a box cut: the tail also sweeps close to the hind feet.
//! The original VAT still carries the shoulders, yoke, wheels and cargo.
use super::stride::MASK;
use bevy::{
    gltf::{Gltf, GltfSkin},
    mesh::VertexAttributeValues,
    prelude::*,
};

const LEGS: [[&str; 3]; 4] = [
    ["ForeL", "ForeLShin", "ForeLHoof"],
    ["ForeR", "ForeRShin", "ForeRHoof"],
    ["HindL", "HindLShin", "HindLHoof"],
    ["HindR", "HindRShin", "HindRHoof"],
];

#[derive(Clone, Copy)]
struct Link {
    leg: u8,
    segment: u8,
}

// The animal is identical on both frames except for +0.058544 tiles
// of shaft clearance. Check both ends before fitting the bind pivots.
fn register(front_left: f32, hind_right: f32) -> Option<u8> {
    for (code, shift) in [(230, 0.), (234, 0.058544)] {
        if (front_left - (0.6955 + shift)).abs() < 0.009
            && (hind_right - (0.0055 + shift)).abs() < 0.009
        {
            return Some(code);
        }
    }
    None
}

// The shader receives the animated normal. Recover the bind normal from
// two spare bytes so it can turn with the new knee instead of the old one.
fn octahedral(normal: Vec3) -> [u8; 2] {
    let n = normal.normalize_or(Vec3::Y);
    let flat = n / (n.x.abs() + n.y.abs() + n.z.abs());
    let [x, y] = if flat.z < 0. {
        [
            (1. - flat.y.abs()).copysign(flat.x),
            (1. - flat.x.abs()).copysign(flat.y),
        ]
    } else {
        [flat.x, flat.y]
    };
    [x, y].map(|v| ((v + 1.) * 127.5).round() as u8)
}

// No vertex of either leg blends thigh directly to hoof. A scalar
// 0..127..254 therefore retains both adjacent joint weights and all
// three exact rigid endpoints. The height fade lives in oxen.wesl.
fn segment(
    links: &[Option<Link>],
    indices: &[u16; 4],
    weights: &[f32; 4],
    y: f32,
) -> Option<(u8, u8)> {
    let mut limb = None;
    let mut total = 0.;
    let mut along = 0.;
    for (&index, &weight) in indices.iter().zip(weights) {
        if weight <= 0. {
            continue;
        }
        let Some(link) = links.get(index as usize)? else {
            continue;
        };
        if limb.is_some_and(|previous| previous != link.leg) {
            return None;
        }
        limb = Some(link.leg);
        total += weight;
        along += weight * f32::from(link.segment);
    }
    let leg = limb?;
    let top = if leg < 2 { 0.265 } else { 0.30 };
    if total <= 0.5 || y >= top {
        return None;
    }
    // Soften the pastern over a few rings while keeping the sole rigid.
    let mut t = along / total;
    if t >= 1. && (0.039..0.09).contains(&y) {
        let falloff = ((0.09 - y) / 0.061).clamp(0., 1.);
        t += 0.40 * (1. + falloff - t);
    }
    Some((leg, (t * 127.).round() as u8))
}

pub(super) fn fit(gltf: &Gltf, skin: &GltfSkin, source: &Mesh, vat: &mut Mesh) {
    use VertexAttributeValues::{Float32x3, Float32x4, Uint8x4, Uint16x4};
    let (
        Some(Float32x3(points)),
        Some(Float32x3(normals)),
        Some(Uint16x4(joints)),
        Some(Float32x4(weights)),
        Some(Uint8x4(masks)),
    ) = (
        source.attribute(Mesh::ATTRIBUTE_POSITION),
        source.attribute(Mesh::ATTRIBUTE_NORMAL),
        source.attribute(Mesh::ATTRIBUTE_JOINT_INDEX),
        source.attribute(Mesh::ATTRIBUTE_JOINT_WEIGHT),
        vat.attribute_mut(MASK),
    )
    else {
        return;
    };
    if [joints.len(), weights.len(), normals.len(), masks.len()]
        .into_iter()
        .any(|n| n != points.len())
    {
        return;
    }

    let mut links = vec![None; skin.joints.len()];
    for (leg, names) in LEGS.iter().enumerate() {
        for (part, &name) in names.iter().enumerate() {
            let Some(slot) = gltf
                .named_nodes
                .get(name)
                .and_then(|node| skin.joints.iter().position(|joint| joint == node))
            else {
                return;
            };
            links[slot] = Some(Link {
                leg: leg as u8,
                segment: part as u8,
            });
        }
    }
    let mut sum = [0.; 4];
    let mut count = [0_u32; 4];
    for ((point, joints), weights) in points.iter().zip(joints).zip(weights) {
        for (&joint, &weight) in joints.iter().zip(weights) {
            if weight > 0.5
                && let Some(Some(Link { leg, segment: 2 })) = links.get(joint as usize)
            {
                sum[*leg as usize] += point[2];
                count[*leg as usize] += 1;
            }
        }
    }
    if count.contains(&0) {
        return;
    }
    let Some(code) = register(sum[0] / count[0] as f32, sum[3] / count[3] as f32) else {
        return;
    };
    for (i, cut) in masks.iter_mut().enumerate() {
        if *cut != [0; 4] {
            continue;
        }
        if let Some((leg, part)) = segment(&links, &joints[i], &weights[i], points[i][1]) {
            let [x, y] = octahedral(Vec3::from_array(normals[i]));
            *cut = [code + leg, part, x, y];
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn both_ends_must_fit_the_same_shaft() {
        assert_eq!(register(0.6955, 0.0055), Some(230));
        assert_eq!(register(0.7538, 0.0639), Some(234));
        assert_eq!(register(0.6955, 0.0639), None);
        assert_eq!(register(0.75, -0.2), None);
    }

    #[test]
    fn shoulder_and_body_are_not_a_lower_leg() {
        let links = [
            None,
            Some(Link { leg: 0, segment: 0 }),
            Some(Link { leg: 0, segment: 1 }),
            Some(Link { leg: 0, segment: 2 }),
            Some(Link { leg: 3, segment: 2 }),
        ];
        let part = |joints, weights, y| segment(&links, &joints, &weights, y);
        let rigid = [1., 0., 0., 0.];
        assert_eq!(part([0; 4], rigid, 0.015), None); // wheel or drawbar
        assert_eq!(part([1; 4], rigid, 0.27), None); // shoulder
        assert_eq!(part([1, 0, 0, 0], [0.47, 0.53, 0., 0.], 0.24), None);
        assert_eq!(part([1, 4, 0, 0], [0.91, 0.09, 0., 0.], 0.2), None);
        assert_eq!(part([1; 4], rigid, 0.218), Some((0, 0)));
        assert_eq!(part([2; 4], rigid, 0.101), Some((0, 127)));
        assert_eq!(part([3; 4], rigid, 0.01), Some((0, 254)));
        assert_eq!(part([4; 4], rigid, 0.001), Some((3, 254)));
    }

    #[test]
    fn adjacent_links_keep_their_weight_and_the_sole_stays_rigid() {
        let links = [0, 1, 2].map(|segment| Some(Link { leg: 2, segment }));
        let knee = segment(&links, &[1, 0, 0, 0], &[0.75, 0.25, 0., 0.], 0.185);
        let ankle = segment(&links, &[2, 1, 0, 0], &[0.75, 0.25, 0., 0.], 0.085);
        let toe = segment(&links, &[2; 4], &[1., 0., 0., 0.], 0.027);
        assert_eq!(knee, Some((2, 95)));
        // Blend away from the rigid hoof near the top of the pastern.
        assert!(matches!(ankle, Some((2, 128..=221))));
        assert_eq!(toe, Some((2, 254)));
    }

    #[test]
    fn packed_normals_retain_both_hemispheres() {
        for dir in [Vec3::NEG_Z, Vec3::Y, Vec3::X, Vec3::new(0.2, -0.5, -0.8)] {
            let [x, y] = octahedral(dir).map(|v| f32::from(v) / 127.5 - 1.);
            let z = 1. - x.abs() - y.abs();
            let t = (-z).max(0.);
            let unpacked = Vec3::new(x - t.copysign(x), y - t.copysign(y), z);
            assert!(unpacked.normalize().dot(dir.normalize()) > 0.9998);
        }
    }
}
