//! Talus lobes follow the same wash painted into the ground. Coarse
//! weathered blocks at the head, grey chips down the centre and ochre
//! grasses on the margins. No high silhouette over a passable tile.
use super::{Quarry, Rng, cut::Corner};
use crate::battlefield::{
    ground_height,
    landforms::runout::{fans, fold},
};
use bevy::prelude::*;
use empire_contracts::map::{MapDocument, TerrainType};
use std::f32::consts::TAU;

fn soil(map: &MapDocument, p: Vec2) -> bool {
    let IVec2 { x, y } = p.floor().as_ivec2();
    (0..map.width).contains(&x)
        && (0..map.height).contains(&y)
        && matches!(
            map.terrain[(y * map.width + x) as usize],
            TerrainType::Grass | TerrainType::Meadow
        )
}

fn slab(map: &MapDocument, rng: &mut Rng, out: &mut Quarry, p: Vec2, dir: Vec2, size: f32) {
    let moss = (fold(p) * 1.72 + rng.range(-0.62, 0.12)).clamp(0., 1.);
    let quartz = Vec3::new(0.83, 0.84, 0.78) * rng.range(0.63, 1.36);
    let green = Vec3::new(0.312, 0.449, 0.169);
    let z = ground_height(map, p.x, p.y);
    let h = (size * rng.range(0.33, 0.89)).min(0.163);
    let top = Corner {
        at: Vec3::new(p.x, z + h, p.y),
        tint: quartz.lerp(green, moss),
    };
    let mut lip = [top; 7];
    let mut base = [top; 7];
    let width = rng.range(0.38, 0.81);
    for k in 0..7 {
        let (s, c) = ((k as f32 + rng.range(-0.22, 0.22)) * TAU / 7.).sin_cos();
        let delta = (dir * c + dir.perp() * (s * width)) * size * rng.range(0.74, 1.14);
        let q = p + delta;
        let a = p + delta * rng.range(0.56, 0.87);
        let y = ground_height(map, q.x, q.y);
        base[k] = Corner {
            at: Vec3::new(q.x, y - 0.026, q.y),
            tint: quartz * 0.29,
        };
        lip[k] = Corner {
            at: Vec3::new(
                a.x,
                ground_height(map, a.x, a.y) + h * (0.71 + 0.19 * c + rng.range(-0.14, 0.1)),
                a.y,
            ),
            tint: quartz.lerp(green, moss * rng.range(0.13, 0.87)) * rng.range(0.63, 1.05),
        };
    }
    for i in 0..7 {
        let j = (i + 1) % 7;
        out.face(top, lip[j], lip[i], 1.);
        out.face(base[i], lip[i], lip[j], 0.86);
        out.face(base[i], lip[j], base[j], 0.81);
    }
}

fn heath(out: &mut Quarry, rng: &mut Rng, root: Vec3, height: f32) {
    let stem = Vec3::new(0.073, 0.071, 0.019);
    let gold = Vec3::new(0.68, 0.42, 0.082);
    let olive = Vec3::new(0.202, 0.276, 0.061);
    let colour = olive.lerp(gold, rng.float().powi(2));
    for j in 0..28 {
        let a = Vec2::from_angle(j as f32 * 2.4);
        let d = Vec3::new(a.x, 0., a.y);
        let high = height * rng.range(0.36, 1.05);
        let side = d.cross(Vec3::Y) * high * 0.123;
        let origin = root + d * rng.range(0., 0.064);
        let knee = origin + (d * 0.37 + Vec3::Y * 0.67) * high;
        let end = origin + (d * rng.range(0.39, 1.16) + Vec3::Y * rng.range(0.62, 1.13)) * high;
        let base = Corner {
            at: origin,
            tint: stem,
        };
        let left = Corner {
            at: knee - side,
            tint: colour * 0.67,
        };
        let right = Corner {
            at: knee + side,
            tint: colour * 0.86,
        };
        let tip = Corner {
            at: end,
            tint: colour * rng.range(0.89, 1.55),
        };
        out.face(base, right, left, 1.);
        out.face(left, right, tip, 1.);
    }
}

pub(super) fn apron(map: &MapDocument, foliage: &mut super::scrub::Thicket) -> super::Apron {
    let mut shards = super::Apron::default();
    for fan in fans(map) {
        let mut rng = Rng::new(
            map.seed as u64,
            (fan.head.x * 10.) as i32,
            (fan.head.y * 10.) as i32,
            283,
        );
        let weight = fold(fan.head);
        if rng.float() > 0.26 + weight * 0.55 {
            continue;
        }
        for _ in 0..(fan.length * 6.8) as i32 {
            let t = rng.range(0.15, 1.).powi(2);
            let side = rng.range(-1., 1.);
            let p = fan.station(t, side);
            if !soil(map, p) {
                continue;
            }
            let scale = (1. - t * 0.83) * (1. - side.abs() * 0.47);
            let size = rng.range(0.13, 0.42) * scale;
            let dir = fan.axis.rotate(Vec2::from_angle(rng.range(-0.73, 0.73)));
            let rock = shards.at(p);
            slab(map, &mut rng, rock, p, dir, size);
            for _ in 0..3 {
                let q = p + Vec2::from_angle(rng.range(0., TAU)) * size * rng.range(0.89, 2.3);
                if !soil(map, q) {
                    continue;
                }
                let chip = size * rng.range(0.15, 0.49);
                slab(map, &mut rng, rock, q, dir, chip);
            }
            if rng.float() < 0.36 + side.abs() * 0.36 {
                let q = p + dir.perp() * size * side.signum();
                if soil(map, q) {
                    let root = Vec3::new(q.x, ground_height(map, q.x, q.y) - 0.027, q.y);
                    let h = rng.range(0.097, 0.25) * (1. - 0.42 * t);
                    heath(foliage.patch(root), &mut rng, root, h);
                }
            }
        }
    }
    shards
}
