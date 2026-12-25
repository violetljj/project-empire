//! Wind calendar. A broken crescent on the deep side of an isolated spring.
//! The main bluff behind it is the natural windstone from terrain_props.
use super::{Ensemble, Kind, Kit, MapDocument, TerrainType, at, carving::*, tile};
use crate::battlefield::water_surface;
use bevy::prelude::*;
use empire_host::battlefield::WaterArea;
use std::f32::consts::{FRAC_1_SQRT_2, TAU};

const SUN: Vec3 = Vec3::new(0.876, 0.571, 0.198);
const MADDER: Vec3 = Vec3::new(0.498, 0.088, 0.037);
const LAKE: Vec3 = Vec3::new(0.067, 0.239, 0.268);

pub(super) fn rings(map: &MapDocument, areas: &[WaterArea], scene: &mut Ensemble) {
    let width = map.width as usize;
    let front = Vec2::splat(FRAC_1_SQRT_2);
    let mid = Vec2::new(map.width as f32, map.height as f32) * 0.5;
    for pool in areas {
        if !(43..=62).contains(&pool.cells.len())
            || pool.open_edges.contains(&true)
            || pool
                .cells
                .iter()
                .any(|&i| map.terrain[i] != TerrainType::DeepWater)
        {
            continue;
        }
        let c = pool
            .cells
            .iter()
            .map(|&i| Vec2::new((i % width) as f32, (i / width) as f32) + 0.5)
            .sum::<Vec2>()
            / pool.cells.len() as f32;
        let Some(y) = water_surface(map, c.x, c.y) else {
            continue;
        };
        let d = c - mid;
        let east = d.dot(-front.perp());
        let depth = d.dot(front);
        let main = if east.abs() > depth.abs() {
            -east.signum()
        } else {
            -depth.signum()
        };
        let frame = at(c, y, front);
        let first = scene.0.len();
        let mut stones = Kit::default();
        // Tallest on the opposite side to the existing wind-cut reef.
        // Fallen teeth on the near shore preserve the open reflection.
        let seed = (c.x * 0.91 + c.y * 1.19).sin();
        let mut count = 0;
        for (i, (x, z, h, r)) in [
            (1.08, -1.49, 1.28, 0.32),
            (1.88, -0.93, 2.52, 0.463),
            (2.43, 0.08, 1.772, 0.371),
            (2.24, 0.91, 0.81, 0.327),
            (1.68, 1.65, 0.464, 0.256),
            (0.95, 1.97, 0.242, 0.267),
            (-1.23, 1.93, 0.537, 0.364),
            (-1.94, 1.38, 0.99, 0.334),
        ]
        .into_iter()
        .enumerate()
        {
            let base = Vec3::new(main * x, 0., z);
            let pos = frame.transform_point(base).xz();
            if !(0..12).all(|j| {
                let q = pos + Vec2::from_angle(TAU * j as f32 / 12.) * r * 1.42;
                tile(map, q) == Some(TerrainType::DeepWater) && water_surface(map, q.x, q.y) == Some(y)
            }) {
                continue;
            }
            let height = h * (1. + 0.087 * seed);
            tooth(&mut stones, base, r, height, seed + i as f32);
            count += 1;
            if i == 1 {
                let top = base + Vec3::Y * (height + 0.79);
                spindle(
                    &mut stones,
                    base + Vec3::Y * (height * 0.773),
                    top,
                    0.049,
                    0.034,
                    OAK,
                );
                spindle(&mut stones, top, top + Vec3::Y * 0.172, 0.067, 0.006, BRASS);
                ring(&mut stones, top, 0.138, 0.027, SUN);
                for (j, tint) in [MADDER, FLAX, LAKE].into_iter().enumerate() {
                    let start = top - Vec3::Y * (0.214 + j as f32 * 0.177);
                    let strip = pennon(tint, 1.38 - j as f32 * 0.193, j as f32);
                    scene.put(
                        strip,
                        frame.mul_transform(Transform::from_translation(start)),
                        Some(Kind::Pennon(seed + 0.81 * j as f32)),
                    );
                }
            }
        }
        if count != 0 {
            scene.mark("calendar", c);
            scene.put(stones, frame, None);
            scene.protect_water(first, c, 3.57);
        }
    }
}

fn tooth(k: &mut Kit, base: Vec3, r: f32, h: f32, seed: f32) {
    let pigment = Vec3::new(0.369, 0.244, 0.162) * (0.93 + 0.14 * seed.cos());
    let cut = |u: f32| Vec3::new(u * 0.143 * seed.cos(), u * h, -u * 0.081);
    let rim = |j: usize, y: f32, size: f32| {
        let a = j as f32 * TAU / 10.;
        let f = 0.96 + 0.076 * (a * 3. + seed).sin();
        let d = Vec3::new(a.cos(), (a * 2. + seed).cos() * 0.086, 0.78 * a.sin());
        base + cut(y) + d * (f * size * r)
    };
    let mut low = std::array::from_fn::<_, 10, _>(|j| rim(j, -0.18, 1.19));
    for (u, s, gain) in [
        (0.10, 1.12, 0.53),
        (0.21, 0.963, 0.87),
        (0.32, 0.91, 0.98),
        (0.364, 0.845, 0.79),
        (0.389, 0.919, 0.947),
        (0.65, 0.79, 1.05),
        (0.741, 0.663, 0.85),
        (0.762, 0.733, 1.18),
        (0.94, 0.715, 1.04),
        (1., 0.51, 1.12),
    ] {
        let high = std::array::from_fn(|j| rim(j, u, s));
        join(k, low, high, pigment * gain);
        low = high;
    }
    low.reverse();
    k.face(&low.map(|v| v.to_array()), (pigment * 1.19).to_array());
    if h < 1.1 {
        return;
    }
    let c = base + cut(0.563) + Vec3::Z * r * 0.668;
    // Old ochre ticks, not an icon on a camera-facing quad.
    spindle(k, c - Vec3::Z * 0.122, c, 0.17, 0.155, OXIDE * 0.8);
    ring(k, c + Vec3::Z * 0.009, 0.129, 0.022, SUN);
    spindle(k, c, c + Vec3::Z * 0.017, 0.058, 0.048, BRASS);
    for i in -2..=2 {
        let x = i as f32 * 0.068;
        let a = c + Vec3::new(x, 0.23, -0.024 - x * x * 1.97);
        bar(k, a, a + Vec3::Y * (0.18 - 0.8 * x.abs()), 0.029, FLAX);
    }
    // Layers of sun-bleached ribbon still knotted around the outcrop.
    for i in 0..10 {
        let a = |j| rim(j, 0.336, 1.016);
        bar(k, a(i), a(i + 1), 0.043, MADDER);
    }
}

fn pennon(tint: Vec3, len: f32, phase: f32) -> Kit {
    let mut k = Kit::default();
    let point = |j: f32, h: f32| {
        let t = j / 14.;
        Vec3::new(
            t * len,
            h * (1. - 0.58 * t) + t * (0.083 * (8. * t + phase).sin() - 0.23),
            t * 0.127 * (11. * t + phase).cos(),
        )
    };
    for i in 0..14 {
        let j = i as f32;
        let c = if i == 2 || i == 10 { SUN } else { tint };
        for (a, b, shade) in [(-0.078, -0.058, FLAX), (-0.058, 0.059, c), (0.059, 0.079, FLAX)] {
            quad(
                &mut k,
                [point(j, a), point(j + 1., a), point(j + 1., b), point(j, b)],
                shade,
            );
        }
    }
    k
}
