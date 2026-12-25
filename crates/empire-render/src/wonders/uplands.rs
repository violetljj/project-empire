//! The old road is the negative space between two fractured springers.
//! The windlass occupies the inner rim of the bowl, not a random mineral
//! placement (the latter would indirectly advertise hidden resources).
use super::{Ensemble, Kit, MapDocument, TerrainType, at, carving::*, tile};
use crate::battlefield::ground_height;
use bevy::prelude::*;
use std::f32::consts::{FRAC_1_SQRT_2, TAU};

mod overgrowth;
mod windlass;

const FRONT: Vec2 = Vec2::splat(FRAC_1_SQRT_2);
const RIGHT: Vec2 = Vec2::new(FRAC_1_SQRT_2, -FRAC_1_SQRT_2);

// A complete grid footprint must fit rock. Prefer the near edge of the
// ridge where the masonry won't be buried inside the terrain's sharp horns.
pub(super) fn seat(map: &MapDocument, rock: &[usize], target: Vec2, from: Vec2, clearance: f32) -> Option<Vec2> {
    let w = map.width as usize;
    let rock_at = |p| tile(map, p) == Some(TerrainType::Rock);
    let mut best = None;
    let mut lowest = f32::INFINITY;
    for &i in rock {
        let mid = Vec2::new((i % w) as f32, (i / w) as f32) + 0.5;
        if target.distance_squared(mid) > 9. * 9. || map.elevation[i] < 2 {
            continue;
        }
        for x in [0., -0.5] {
            for z in [0., -0.5] {
                let p = mid + Vec2::new(x, z);
                let d = p - target;
                let score = d.length_squared() - 1.16 * d.dot(from);
                if score >= lowest {
                    continue;
                }
                if [-clearance, 0., clearance].into_iter().all(|u| {
                    [-clearance, 0., clearance]
                        .into_iter()
                        .all(|v| rock_at(p + Vec2::new(u, v)))
                }) {
                    best = Some(p);
                    lowest = score;
                }
            }
        }
    }
    best
}

pub(super) fn gates(map: &MapDocument, rock: &[usize], scene: &mut Ensemble) {
    let shape = Vec2::new(map.width as f32, map.height as f32);
    for (rear, u) in [(true, 0.39), (false, 0.61)] {
        let centre = shape * u;
        let mut pair = Vec::new();
        for side in [-1., 1.] {
            let target = centre + RIGHT * side * 1.83;
            if let Some(p) = seat(map, rock, target, FRONT - RIGHT * side, 0.94)
                && side * (p - centre).dot(RIGHT) > 1.5
            {
                pair.push((p, side));
            }
        }
        if pair.len() != 2 {
            continue;
        }
        scene.mark("roots", (pair[0].0 + pair[1].0) * 0.5);
        for (p, side) in pair {
            let height = ground_height(map, p.x, p.y);
            let mut k = Kit::default();
            let tall = rear == (side < 0.);
            gate(&mut k, -side, tall);
            let origin = at(p, height - 0.23, FRONT).with_scale(Vec3::splat(if rear { 1. } else { 0.86 }));
            scene.put(k, origin, None);
        }
    }
}

const MOSS: Vec3 = Vec3::new(0.061, 0.092, 0.024);
const STONE: Vec3 = Vec3::new(0.094, 0.114, 0.113);
fn gate(k: &mut Kit, dir: f32, tall: bool) {
    let v = |x, y, z| Vec3::new(dir * x, y, z);
    // Splayed, rusticated foot and alternately bonded pier. Soften every
    // corner, including the joints that break at an angle under the arch.
    for i in 0..10 {
        let y = -0.48 + i as f32 * 0.315;
        let width = if i < 5 { 1.33 } else { 1.13 };
        let cut = if i % 2 == 0 { 0.38 } else { 0.64 };
        for (mid, w) in [(-0.5 * (1. - cut), cut), (0.5 * cut, 1. - cut)] {
            let c = 0.76 + 0.16 * (y * 3. + mid * 4.).cos() + 0.075 * y.max(0.);
            ashlar(
                k,
                v(mid * width, y, 0.),
                Vec3::new(w * width - 0.009, 0.31, width * 0.82),
                STONE * c,
            );
        }
    }
    for (y, w, h) in [
        (0.93, 1.48, 0.15),
        (1.08, 1.25, 0.09),
        (2.5, 1.24, 0.095),
        (2.62, 1.41, 0.15),
    ] {
        ashlar(k, v(0., y, 0.), Vec3::new(w, h, w * 0.88), STONE * 1.09);
    }
    // Shadowed niche with a cast openwork sun on the front.
    ashlar(
        k,
        v(0., 1.805, 0.477),
        Vec3::new(0.74, 1.25, 0.086),
        SLATE * 0.129,
    );
    for s in [-1., 1.] {
        let p = v(0.43 * s, 1.19, 0.52);
        spindle(k, p, p + Vec3::Y * 1.24, 0.096, 0.071, STONE * 0.95);
        ashlar(k, p + Vec3::Y * 1.18, Vec3::new(0.23, 0.128, 0.21), STONE);
        bar(k, v(0., 1.37, 0.56), v(0.225 * s, 1.79, 0.56), 0.05, OXIDE);
    }
    let med = v(0., 1.94, 0.55);
    ring(k, med, 0.232, 0.048, OXIDE);
    ring(k, med + Vec3::Z * 0.027, 0.173, 0.024, BRASS * 0.47);
    for i in 0..8 {
        let d = Vec2::from_angle(i as f32 * TAU / 8.);
        let ray = v(d.x, d.y, 0.);
        bar(k, med + ray * 0.075, med + ray * 0.205, 0.024, BRASS * 0.74);
    }
    spindle(k, med, med + Vec3::Z * 0.089, 0.121, 0.069, BRASS * 0.45);
    overgrowth::fracture(k, dir, tall);
    // A lightning-split cedar has grown into the outside face.
    let wood = Vec3::new(0.052, 0.029, 0.014);
    let heave = if tall { 1. } else { 0.74 };
    let spine = [
        v(-0.54, 0., -0.09),
        v(-0.69, 1.4, -0.056),
        v(-0.49, 2.47, -0.11),
        v(-0.68, 3.08, -0.08),
        v(-0.75, 4.22 * heave, -0.21),
    ];
    let radii = [0.36, 0.24, 0.29, 0.195, 0.095];
    for i in 0..4 {
        spindle(
            k,
            spine[i],
            spine[i + 1],
            radii[i],
            radii[i + 1],
            wood * (0.91 + i as f32 * 0.076),
        );
    }
    overgrowth::root(k, dir, tall);
    let fork = v(-0.30, 3.56, -0.14);
    spindle(k, spine[2], fork, 0.19, 0.085, wood);
    spindle(k, fork, v(-0.08, 3.81, -0.04), 0.083, 0.025, CUT * 0.245);
    for i in 0..7 {
        let a = i as f32 * TAU / 7.;
        let p = spine[2] + v(a.sin() * 0.14, 0., a.cos() * 0.14);
        let b = v(
            -0.53 + 0.22 * a.cos(),
            1.86 + 0.23 * a.sin(),
            0.37 + 0.18 * a.cos(),
        );
        let c = v(-0.37 + 0.29 * a.sin(), 1.046, 0.60);
        let d = v(-0.18 + 0.51 * a.cos(), 0.48, 0.62);
        let tip = v(-0.13 + 0.57 * a.sin(), -0.051, 0.71);
        for (s, t, r, u) in [
            (p, b, 0.087, 0.071),
            (b, c, 0.069, 0.045),
            (c, d, 0.045, 0.037),
            (d, tip, 0.036, 0.016),
        ] {
            spindle(k, s, t, r, u, wood * (1.18 + 0.22 * a.cos()));
        }
    }
    for row in 0..4 {
        let x = (row as f32 * 8.).sin() * 0.23 - 0.36;
        let mut q = v(x, 2.69, 0.638);
        for j in 0..(3 + row % 4) {
            let u = (row * 13 + j * 3) as f32;
            let p = q + v(u.cos() * 0.079, -0.14, 0.01);
            bar(k, q, p, 0.018, MOSS * 0.61);
            let across = v(0.088, 0.014 * u.cos(), 0.);
            quad(
                k,
                [q, p + across, p - Vec3::Y * 0.084, p - across],
                MOSS * (1.03 + 0.36 * u.sin()),
            );
            q = p;
        }
    }
}

pub(super) fn headframes(map: &MapDocument, rock: &[usize], scene: &mut Ensemble) {
    let shape = Vec2::new(map.width as f32, map.height as f32);
    // Opposed shoulders flanking the western and eastern descents.
    for (u, v, front) in [(0.36, 0.339, Vec2::Y), (0.64, 0.661, Vec2::NEG_Y)] {
        let target = shape * Vec2::new(u, v);
        if let Some(p) = seat(map, rock, target, front, 1.42).or_else(|| seat(map, rock, target, front, 0.96)) {
            let h = ground_height(map, p.x, p.y);
            scene.mark("windlass", p);
            scene.put(windlass::scaffold(), at(p, h - 0.14, front), None);
        }
    }
}
