//! Wind calendar. A broken crescent on the deep side of an isolated spring.
//! The main bluff behind it is the natural windstone from terrain_props.
use super::{Ensemble, Kind, Kit, MapDocument, TerrainType, at, carving::*, tile};
use crate::battlefield::water_surface;
use bevy::prelude::*;
use empire_host::battlefield::WaterArea;
use std::f32::consts::{FRAC_1_SQRT_2, TAU};

mod solstice;

const SUN: Vec3 = Vec3::new(0.876, 0.571, 0.198);
const MADDER: Vec3 = Vec3::new(0.498, 0.088, 0.037);
const LAKE: Vec3 = Vec3::new(0.067, 0.239, 0.268);

// One rule for the wind-carved reef, the calendar and its reflection
// layer. No river ford or inlet ending at a map border is a spring.
pub(crate) fn is_spring(map: &MapDocument, pool: &WaterArea) -> bool {
    (43..=62).contains(&pool.cells.len())
        && !pool.open_edges.contains(&true)
        && pool
            .cells
            .iter()
            .all(|&i| map.terrain[i] == TerrainType::DeepWater)
}

pub(crate) fn spring_centre(map: &MapDocument, pool: &WaterArea) -> Option<Vec2> {
    if !is_spring(map, pool) {
        return None;
    }
    let width = map.width as usize;
    let sum = pool
        .cells
        .iter()
        .map(|&i| Vec2::new((i % width) as f32, (i / width) as f32) + 0.5)
        .sum::<Vec2>();
    Some(sum / pool.cells.len() as f32)
}

/// A quiet patch of open water in front of the windstone. Keep both
/// the reflection and the full swimming circuit clear of the stone.
pub(crate) fn mirror_pool(centre: Vec2) -> Vec2 {
    centre + Vec2::splat(0.133)
}
pub(crate) const OPEN_POOL: f32 = 1.42;

pub(super) fn rings(map: &MapDocument, areas: &[WaterArea], scene: &mut Ensemble) {
    let front = Vec2::splat(FRAC_1_SQRT_2);
    let mid = Vec2::new(map.width as f32, map.height as f32) * 0.5;
    for pool in areas {
        let Some(c) = spring_centre(map, pool) else {
            continue;
        };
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
                tile(map, q) == Some(TerrainType::DeepWater)
                    && water_surface(map, q.x, q.y) == Some(y)
            }) {
                continue;
            }
            let age = seed + i as f32;
            let height = h
                * (1.
                    + 0.087 * seed
                    + if i == 1 {
                        0.
                    } else {
                        0.149 * (age * 3.87).sin()
                    });
            let crown = solstice::tooth(&mut stones, base, r, height, age, i);
            count += 1;
            if i == 1 {
                let top = solstice::mast(&mut stones, crown);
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
            scene.protect_water(first, c, 3.57, None);
        }
    }
}

fn pennon(tint: Vec3, len: f32, phase: f32) -> Kit {
    let mut k = Kit::default();
    // Handwoven streamers: a turned selvedge and two sun-dyed bars.
    // Both ends of each bar take the twist of the strip beneath them.
    k.linen(26, 5, |i, j| {
        let t = i as f32 / 26.;
        let v = [0., 0.096, 0.25, 0.73, 0.904, 1.][j];
        let twist = (8. * t + phase).sin() * (0.68 * t);
        let (sn, cs) = twist.sin_cos();
        let drop = 0.074 * (1. - 2. * v) * (1. - 0.55 * t);
        let x = t * len
            + if i == 26 {
                0.019 * (v * 13. + phase).sin()
            } else {
                0.
            };
        let p = Vec3::new(
            x,
            drop * cs + t * (0.073 * (8. * t + phase).sin() - 0.23),
            drop * sn + t * 0.127 * (11. * t + phase).cos(),
        );
        let dye = match (i, j) {
            (_, 0 | 5) => FLAX,
            (_, 1 | 4) => tint * 0.61,
            (4 | 5 | 19 | 20, _) => SUN,
            _ => tint,
        };
        (p, dye * (0.926 + 0.093 * (13. * t + v).cos()))
    });
    k
}
