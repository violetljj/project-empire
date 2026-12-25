//! A conservative horizontal clearance test. Furniture may intersect the
//! paving course, but not the masonry above it, the usher or the gate.
use super::Order;
use bevy::prelude::*;

impl Order {
    fn envelope(self) -> Vec3 {
        // Half-width, full height, half-depth, in local model space.
        match self {
            Self::Monument => Vec3::new(0.326, 1.42, 0.227),
            Self::Token => Vec3::new(0.214, 1.25, 0.137),
        }
    }
}

pub(super) fn place(mesh: &Mesh, half: Vec2, order: Order) -> Option<Transform> {
    let mut blocks = Vec::new();
    for triangle in mesh.triangles().ok()? {
        let [a, b, c] = triangle.vertices;
        let low = a.min(b).min(c);
        let high = a.max(b).max(c);
        if high.y > 0.19 && low.y < 1.62 && (high.x > half.x - 0.78 || high.z > half.y - 0.78) {
            blocks.push((low, high.xz()));
        }
    }
    socket(&blocks, half, order)
}

fn socket(blocks: &[(Vec3, Vec2)], half: Vec2, order: Order) -> Option<Transform> {
    let sizes = match order {
        Order::Monument => &[1.1, 1., 0.85, 0.72, 0.60, 0.5][..],
        Order::Token => &[0.93, 0.79, 0.64, 0.53][..],
    };
    for &scale in sizes {
        let bounds = order.envelope() * scale;
        // Local -X hosts the existing standard. Retain the central stair
        // even in the hamlet version where it has no railings.
        for side in [false, true] {
            let (a, depth, border) = if side {
                (half.y, half.x, 0.10)
            } else {
                (half.x, half.y, 0.40)
            };
            let far = depth - bounds.z - 0.012;
            let mut offset = a - bounds.x - 0.02;
            while offset >= bounds.x + border {
                let (pos, pad, yaw) = if side {
                    (
                        Vec2::new(far, offset),
                        bounds.zx(),
                        std::f32::consts::FRAC_PI_2,
                    )
                } else {
                    (Vec2::new(offset, far), bounds.xz(), 0.)
                };
                let blocked = blocks.iter().any(|&(low, high)| {
                    low.y < bounds.y
                        && (pos + pad).cmpgt(low.xz()).all()
                        && (pos - pad).cmplt(high).all()
                });
                if !blocked {
                    return Some(
                        Transform::from_xyz(pos.x, 0., pos.y)
                            .with_rotation(Quat::from_rotation_y(yaw))
                            .with_scale(Vec3::splat(scale)),
                    );
                }
                offset -= 0.065;
            }
        }
    }
    None
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::heritage::{Tradition::*, *};
    use std::collections::BTreeSet;

    #[test]
    fn no_public_lane_or_masonry_is_sacrificed_for_a_monument() {
        let mut p = Plot::new("town_center", 0, 12, 2.);
        p.half = Vec2::splat(2.);
        assert_eq!(Order::at(&p), Some(Order::Monument));
        p.passage = true;
        assert!(Order::at(&p).is_none());
        let wall = (Vec3::new(-2., 0., 1.3), Vec2::splat(2.));
        let flank = (Vec3::new(1.2, 0., -2.), Vec2::splat(2.));
        for order in [Order::Monument, Order::Token] {
            assert!(socket(&[wall, flank], p.half, order).is_none());
            let fit = socket(&[wall], p.half, order).expect("free flank");
            assert!(fit.translation.x > 1.5 && fit.translation.z < 1.3);
        }
    }

    #[test]
    fn eight_distinct_silhouettes_stay_inside_the_survey_volume() {
        for order in [Order::Monument, Order::Token] {
            let mut shapes = BTreeSet::new();
            let bound = order.envelope();
            for style in [Aegis, Jade, Steppe, North, Oasis, Sun, Purple, Forge] {
                let mesh = order.sculpt(style);
                let p = mesh
                    .attribute(Mesh::ATTRIBUTE_POSITION)
                    .unwrap()
                    .as_float3()
                    .unwrap();
                assert!(p.len() > 80);
                let mut high = Vec3::ZERO;
                for point in p {
                    let v = Vec3::from(*point).abs();
                    assert!(v.cmple(bound).all(), "{style:?} {order:?} {v:?}");
                    high = high.max(v);
                }
                shapes.insert((p.len(), high.to_array().map(f32::to_bits)));
            }
            assert_eq!(shapes.len(), 8);
        }
    }
}
