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
    // A dark sheath curls into a narrow blade. Share its shoulder in
    // the mesh so the light travels up the stalk, not across a hard
    // triangle at its fattest point. Four blades, five vertices each.
    for i in 0..4 {
        let away = across(Vec2::from_angle(i as f32 * 2.4 + a * 4.));
        let age = grain(seed, i);
        let start = foot + away * height * (0.041 + 0.118 * age);
        let side = Vec3::Y.cross(away) * height * if wheat { 0.028 } else { 0.048 };
        let spread = if wheat { 0.27 } else { 0.67 };
        let bend = (away * (0.15 + spread * age) * height) + wind;
        let rise = height * (1. - age * 0.57);
        let tip = start + bend + Vec3::Y * rise;
        let knee = start + bend * 0.32 + Vec3::Y * (rise * 0.69 + height * age * 0.103);
        let green = tint * (0.83 + 0.23 * grain(seed, i + 5));
        mesh.surface::<2>(2, false, Some((tip, green * 1.19)), |j, row| {
            let s = if j == 0 { -1. } else { 1. };
            if row == 0 {
                (start + side * s, green * (0.52 + 0.07 * s))
            } else {
                let turn = side * 0.54 + away * (height * 0.012);
                (knee + turn * s, green * (0.89 + 0.101 * s))
            }
        });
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

// Below the split face a soft collar is already in shadow. Let the
// fresh edge catch light at one end only: a level, radial bevel makes
// even scattered shale look like little timber blocks.
fn chip(mesh: &mut MeshBuilder, at: Vec3, axis: Vec2, size: f32, tint: Vec3) {
    let seed = at.x.to_bits().rotate_left(17) ^ at.z.to_bits();
    let x = across(axis) * size;
    let z = across(axis.perp()) * size * (0.33 + 0.38 * grain(seed, 2));
    let height = size * (0.16 + 0.186 * grain(seed, 8));
    let tilt = size * (0.29 * grain(seed, 13) - 0.145);
    let ledge = 0.48 + 0.29 * grain(seed, 5);
    let worn = Vec3::new(0.357, 0.306, 0.246);
    let centre = at + Vec3::Y * height;
    mesh.surface::<6>(3, true, Some((centre, tint * 1.052)), |i, row| {
        let (u, v) = [
            (-0.983, -0.23),
            (-0.32, -1.),
            (0.758, -0.603),
            (1., 0.127),
            (0.294, 1.),
            (-0.639, 0.79),
        ][i];
        let bite = 0.73 + 0.376 * grain(seed, 17 + i as u32);
        let inset = ledge + 0.13 * v - 0.072 * u;
        let lateral = (x * u + z * v) * bite;
        let edge = height + tilt * u;
        let (span, y, colour) = [
            (1.09, -0.63 * size - 0.012, worn * 0.62),
            (0.97, edge * (0.4 + 0.19 * v), tint.lerp(worn, 0.29) * 0.94),
            (
                inset,
                height + tilt * u * inset * bite,
                tint * (1.05 + 0.139 * v + 0.073 * u),
            ),
        ][row];
        (at + lateral * span + Vec3::Y * y, colour)
    });
}

// A few leaf-thin spalls go with the larger flakes. Two five-sided
// shoulders take the same triangle budget as one three-ring stone.
fn splinter(mesh: &mut MeshBuilder, at: Vec3, axis: Vec2, size: f32, tint: Vec3) {
    let x = across(axis) * size;
    let z = across(axis.perp()) * size * 0.48;
    let tip = at + Vec3::Y * size * 0.229;
    mesh.surface::<5>(2, true, Some((tip, tint)), |i, row| {
        let (u, v) = [
            (-1., -0.48),
            (0.173, -1.),
            (1., -0.092),
            (0.4, 0.82),
            (-0.505, 0.79),
        ][i];
        let (width, y, gain) = [
            (1.26, -0.62, 0.59),
            (0.83, 0.222 + u * 0.136, 1.061 + v * 0.13),
        ][row];
        (
            at + (x * u + z * v) * width + Vec3::Y * size * y,
            tint * gain,
        )
    });
}

fn footslope(mesh: &mut MeshBuilder, paint: &Paint, pose: &Transform, half: Vec2, debris: Vec3) {
    let centre = pose.translation.xz();
    let axis = (pose.rotation * Vec3::X).xz();
    let seed = centre.x.to_bits().rotate_left(13) ^ centre.y.to_bits();
    // Two broken fans, not a ring that looks like a selection marker.
    for i in 0..17 {
        let q = grain(seed, i);
        let fan = if i < 10 { 0. } else { 2.34 };
        let radial = Vec2::from_angle(fan + grain(seed, 31) * std::f32::consts::TAU + q * 1.27);
        let dist = grain(seed, i + 64);
        let offset = axis.rotate(radial * (half + 0.03 + dist * 0.31));
        if let Some(at) = root(paint, centre + offset) {
            if i % 3 == 0 {
                tuft(mesh, at, seed ^ i, 0.13 + 0.11 * q, false);
            } else {
                let scale = (0.045 + 0.092 * (1. - dist)) * (0.66 + 0.48 * q);
                let dirt = Vec3::new(0.442, 0.382, 0.306);
                let tint = debris.lerp(dirt, dist * 0.62) * (0.78 + 0.27 * grain(seed, 84 + i));
                // A split flake keeps the strike of its parent bed until
                // it rolls away. Avoid the spokes of a circular marker.
                let run = Vec2::from_angle((q - 0.5) * 0.98 + dist * 1.712);
                let run = axis.rotate(run);
                if matches!(i, 2 | 5 | 7 | 14) {
                    splinter(mesh, at, run, scale * 0.68, tint);
                    let tip = at.xz() + (run * 0.63 + run.perp() * 0.79) * scale;
                    if let Some(toe) = root(paint, tip) {
                        splinter(
                            mesh,
                            toe,
                            run.rotate(Vec2::new(0.6, -0.8)),
                            scale * 0.41,
                            tint * 1.08,
                        );
                    }
                } else {
                    chip(mesh, at, run, scale, tint);
                }
            }
        }
    }
}

// Below the eaves, rain exposes a narrow run of stones. Plants collect
// in pockets just beyond it; keep the front steps and cart apron bare.
fn dripline(mesh: &mut MeshBuilder, paint: &Paint, lot: Lot, seed: u32) {
    let side = lot.front.perp();
    for sign in [-1., 1.] {
        let along = grain(seed, if sign < 0. { 82 } else { 96 }) - 0.68;
        let foot =
            lot.centre + side * (sign * lot.plot.half.x) + lot.front * (along * lot.plot.half.y);
        for i in 0..22 {
            let key = seed ^ if sign > 0. { i + 73 } else { i + 131 };
            let t = grain(key, 5) * 2. - 1.;
            let length = (0.86 - along.abs()).min(0.48) * lot.plot.half.y;
            let depth = 0.09 + (1. - t * t) * grain(key, 6) * 0.65;
            let p = foot + lot.front * (t * length) + side * (depth * sign);
            let Some(at) = root(paint, p) else { continue };
            let mask = paint.texel(p);
            if mask[0] > 145 || mask[2] > 136 {
                continue;
            }
            if depth < 0.33 || grain(key, 12) < 0.18 {
                let tint = Vec3::new(0.55, 0.48, 0.36) * (0.82 + 0.39 * grain(key, 2));
                chip(mesh, at, lot.front, 0.049 + 0.095 * grain(key, 3), tint);
            } else {
                let tall = (0.114 + 0.178 * grain(key, 3)) * (1. - 0.43 * t.abs());
                tuft(mesh, at, key, tall, false);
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
    if lot.plot.role() == "town_center" {
        dripline(mesh, paint, lot, seed);
    }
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
    for (pose, half, debris) in beds.exposures() {
        footslope(mesh, paint, pose, half, debris);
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
