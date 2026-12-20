//! A move closes like a seal; attack-ground has four inward teeth. Both
//! leave the clicked centre visible and use a one-pixel ink edge on stone.
use super::{PlacementGizmos, contact::Rim, on_ground};
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use std::f32::consts::{FRAC_PI_2, TAU};

const DARK: Color = Color::srgb(0.105, 0.068, 0.048);
const PEARL: Color = Color::linear_rgb(2.1, 1.92, 1.42);
const VERMILION: Color = Color::linear_rgb(2.4, 0.13, 0.045);

pub(super) fn acknowledge(
    ink: &mut Gizmos<PlacementGizmos>,
    map: &BattlefieldMap,
    point: Vec2,
    attack: bool,
    age: f32,
    rim: Rim,
) {
    let at = |dir: Vec2, radius: f32| {
        let p = point + dir * radius;
        on_ground(map, p.x, p.y)
    };
    let open = (1. - age).powi(3);
    let opacity = 1. - age * age;
    let radius = (0.35 + 0.46 * open).max(rim.width * 6.5);
    let tint = if attack { VERMILION } else { PEARL };
    let colour = tint.with_alpha(opacity);
    let layers = [(rim.width, DARK.with_alpha(0.76 * opacity)), (0., colour)];
    for (delta, line) in layers {
        let r = radius + delta;
        if attack {
            for quarter in 0..4 {
                let side = rim.near.rotate(Vec2::from_angle(quarter as f32 * FRAC_PI_2));
                let tip = at(side, radius * 0.55 + delta);
                let shoulder = |angle| at(side.rotate(Vec2::from_angle(angle)), r);
                ink.linestrip([shoulder(-0.69), shoulder(-0.29), tip, shoulder(0.29), shoulder(0.69)], line);
            }
        } else {
            let gap = 0.065 + 0.31 * open;
            for side in [rim.near, -rim.near] {
                ink.linestrip(
                    (0..=18).map(|i| {
                        let angle = (i as f32 / 9. - 1.) * (FRAC_PI_2 - gap);
                        at(side.rotate(Vec2::from_angle(angle)), r)
                    }),
                    line,
                );
            }
        }
    }
    if !attack {
        let seed = (0.105 + open * 0.036).max(rim.width * 1.7);
        ink.linestrip((0..=4).map(|i| at(rim.near.rotate(Vec2::from_angle(i as f32 * FRAC_PI_2)), seed)), colour);
    }
}

/// The near lip alone stays legible through a roof at a rally point.
/// The pole and cloth are ordinary depth-tested scenery.
pub(super) fn socket(ink: &mut Gizmos<PlacementGizmos>, map: &BattlefieldMap, point: Vec2, rim: Rim) {
    let lip = |i: i32| {
        let p = point + rim.near.rotate(Vec2::from_angle(i as f32 * 0.21)) * 0.27;
        on_ground(map, p.x, p.y)
    };
    ink.linestrip((-5..=5).map(lip), PEARL.with_alpha(0.88));
    for sign in [1, -1] {
        ink.line_gradient(lip(sign * 5), lip(sign * 8), PEARL.with_alpha(0.88), PEARL.with_alpha(0.));
    }
}

/// A barred seal in the camera plane, not a second attack symbol. Set
/// the diagonal in screen space so it cannot align with either grid axis.
pub(super) fn blocked(ink: &mut Gizmos<PlacementGizmos>, map: &BattlefieldMap, point: Vec2, rim: Rim) {
    let centre = on_ground(map, point.x, point.y);
    let axis = Vec3::new(rim.near.x, 0., rim.near.y);
    let right = Vec3::Y.cross(axis);
    let up = Vec3::Y * 0.8165 - axis * 0.57735;
    let r = (rim.width * 8.).clamp(0.26, 0.41);
    let at = |a: f32, radius: f32| centre + (right * a.cos() + up * a.sin()) * radius;
    for (delta, tint) in [(rim.width, DARK.with_alpha(0.9)), (0., VERMILION)] {
        ink.linestrip((0..=32).map(|i| at(i as f32 * TAU / 32., r + delta)), tint);
        let d = (right * 0.65 + up * 0.76) * (r * 0.91);
        ink.line(centre - d - up * delta, centre + d - up * delta, tint);
    }
}
