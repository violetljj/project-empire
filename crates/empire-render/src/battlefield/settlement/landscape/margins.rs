//! Broken, planted edges for known resources and completed plots. Keep the
//! doorway and wheel ruts bare. Nothing here participates in path finding.
use super::super::outcrops::Outcrops;
use super::{Lot, MeshBuilder, Paint};
use crate::battlefield::{ground_height, is_water};
use bevy::prelude::*;

fn grain(seed: u32, n: u32) -> f32 {
    let mut h = seed.wrapping_add(n.wrapping_mul(0x9e37_79b9));
    h = (h ^ (h >> 16)).wrapping_mul(0x7feb_352d);
    ((h ^ (h >> 15)) >> 8) as f32 / 16_777_216.
}

fn root(paint: &Paint, p: Vec2) -> Option<Vec3> {
    let map = paint.map;
    let extent = Vec2::new(map.width as f32, map.height as f32);
    if p.min_element() < 0.21
        || (extent - p).min_element() < 0.21
        || is_water(map.terrain[p.y as usize * map.width as usize + p.x as usize])
    {
        return None;
    }
    let mask = paint.texel(p);
    if mask[1] > 45 || mask[3] > 20 {
        return None;
    }
    Some(Vec3::new(p.x, ground_height(map, p.x, p.y), p.y))
}

fn across(v: Vec2) -> Vec3 {
    Vec3::new(v.x, 0., v.y)
}

// Wind-combed pairs of leaves, with a single bent ear above the clump.
// Warm ochre belongs to the head; stems are darker than the harvested straw.
fn tuft(mesh: &mut MeshBuilder, at: Vec3, seed: u32, height: f32, wheat: bool) {
    let a = grain(seed, 7);
    let straw = Vec3::new(0.78, 0.61, 0.31);
    let green = Vec3::new(0.42, 0.48, 0.23);
    let tint = if wheat { straw } else { green } * (0.78 + 0.23 * a);
    let foot = at - Vec3::Y * 0.022;
    let wind = Vec3::new(0.21, 0., 0.095) * height;
    for i in 0..5 {
        let away = across(Vec2::from_angle(i as f32 * 2.4 + a * 4.));
        let side = Vec3::Y.cross(away) * height * if wheat { 0.033 } else { 0.068 };
        let spread = if wheat { 0.32 } else { 0.47 };
        let tip = foot + wind + (away * spread + Vec3::Y * (0.4 + 0.5 * grain(seed, i))) * height;
        let knee = foot.lerp(tip, 0.6) + Vec3::Y * (height * 0.19);
        mesh.tri(foot, knee - side, knee + side, tint * 0.79);
        mesh.tri(
            knee + side,
            knee - side,
            tip,
            tint * (0.98 + 0.2 * grain(seed, i + 5)),
        );
    }
    if wheat {
        let tip = at + Vec3::Y * height + wind;
        let side = Vec3::new(0.024, 0., -0.024) * height;
        let shoulder = at.lerp(tip, 0.78);
        mesh.tri(foot, shoulder - side, shoulder + side, tint);
        mesh.tri(
            shoulder + side,
            shoulder - side,
            tip + wind * 0.37,
            straw * 1.12,
        );
    }
}

// Chipped, bedded stone. Bury the foot of the cut instead of balancing
// a regular polyhedron on the centre sample of the slope.
fn chip(mesh: &mut MeshBuilder, at: Vec3, axis: Vec2, size: f32, tint: Vec3) {
    let x = across(axis) * size;
    let z = across(axis.perp()) * size * 0.63;
    let rim = [-x - z * 0.4, -x * 0.21 + z, x, x * 0.47 - z];
    let top = at + Vec3::Y * (size * 0.84) - x * 0.11;
    for i in 0..4 {
        let a = rim[i];
        let b = rim[(i + 1) % 4];
        let shoulder = |v: Vec3| at + Vec3::Y * (size * 0.38) + v * 0.81;
        let base = at - Vec3::Y * (size + 0.028);
        mesh.tri(top, shoulder(a), shoulder(b), tint);
        mesh.quad(shoulder(a), base + a, base + b, shoulder(b), tint * 0.67);
    }
}

fn footslope(mesh: &mut MeshBuilder, paint: &Paint, pose: &Transform, half: Vec2) {
    let centre = pose.translation.xz();
    let axis = (pose.rotation * Vec3::X).xz();
    let seed = centre.x.to_bits().rotate_left(13) ^ centre.y.to_bits();
    // Two broken fans, not a ring that looks like a selection marker.
    for i in 0..17 {
        let q = grain(seed, i);
        let fan = if i < 11 { 0. } else { 2.68 };
        let radial = Vec2::from_angle(fan + grain(seed, 31) * std::f32::consts::TAU + q * 1.62);
        let dist = grain(seed, i + 64);
        let offset = axis.rotate(radial * (half + 0.03 + dist * 0.31));
        if let Some(at) = root(paint, centre + offset) {
            if i % 3 == 0 {
                tuft(mesh, at, seed ^ i, 0.13 + 0.11 * q, false);
            } else {
                let scale = (0.057 + 0.12 * (1. - dist)) * (0.62 + 0.49 * q);
                let tint = Vec3::new(0.60, 0.54, 0.46) * (0.76 + 0.35 * q);
                chip(mesh, at, axis.rotate(radial.perp()), scale, tint);
            }
        }
    }
}

fn fringe(mesh: &mut MeshBuilder, paint: &Paint, lot: Lot) {
    let field = lot.plot.field();
    if !lot.complete
        || !(field
            || matches!(
                lot.plot.role(),
                "mill" | "house" | "town_center" | "granary"
            ))
    {
        return;
    }
    let seed = lot.centre.x.to_bits().rotate_right(7) ^ lot.centre.y.to_bits();
    // Follow the wall tangent. Stalks break the rows at alternating ends;
    // at a dwelling, shade-loving weeds sit only at the back corners.
    for i in 0..if field { 42 } else { 10 } {
        let s = grain(seed, i);
        let front = if i % 2 == 0 {
            lot.front
        } else {
            lot.front.perp()
        };
        let side = if i % 4 < 2 { 1. } else { -1. };
        let half = if i % 2 == 0 {
            lot.plot.half
        } else {
            lot.plot.half.yx()
        };
        let t = if field { 2. * s - 1. } else { s * 0.39 - 0.89 };
        if i % 4 == 0 && (!field || t.abs() < 0.54) {
            continue;
        }
        let d = grain(seed, i + 60);
        let offset = if field {
            -0.26 + 0.42 * d
        } else {
            0.07 + 0.16 * d
        };
        let p = lot.centre + front * (side * (half.y + offset)) + front.perp() * (half.x * t);
        let Some(at) = root(paint, p) else { continue };
        let wheat = field && d < 0.73;
        let height = if wheat {
            0.29 + s * 0.19
        } else {
            0.11 + s * 0.12
        };
        tuft(mesh, at, seed ^ i, height, wheat);
    }
}

pub(super) fn dress(mesh: &mut MeshBuilder, paint: &Paint, lots: &[Lot], beds: &Outcrops) {
    for (pose, half) in beds.exposures() {
        footslope(mesh, paint, pose, half);
    }
    for &lot in lots {
        fringe(mesh, paint, lot);
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::{Plot, blank, tests::valley};
    use super::*;

    #[test]
    fn rotated_headland_is_repeatable_but_stays_off_the_lane_and_construction() {
        let map = valley();
        let field = Plot::new("farm", 0, 1, 1.);
        let at = Transform::from_xyz(5., 0., 6.).with_rotation(Quat::from_rotation_y(1.2));
        let render = |complete, wheel| {
            let mut image = blank(&map);
            let pixels = image.data.as_mut().unwrap();
            for channel in pixels.iter_mut().skip(3).step_by(4) {
                *channel = wheel;
            }
            let paint = Paint {
                pixels,
                map: &map,
                cache: None,
            };
            let mut mesh = MeshBuilder::default();
            fringe(
                &mut mesh,
                &paint,
                Lot::new(Entity::PLACEHOLDER, &field, &at, complete),
            );
            mesh.points
        };
        let crop = render(true, 0);
        assert!(!crop.is_empty() && crop.len() <= 42 * 36);
        assert!(crop.iter().all(|p| Vec3::from_array(*p).is_finite()));
        assert_eq!(crop, render(true, 0));
        assert!(render(true, 255).is_empty());
        assert!(render(false, 0).is_empty());
    }
}
