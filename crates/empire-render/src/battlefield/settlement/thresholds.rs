//! A shared strip of worn cobbles for a gallery, rain-stained foundations,
//! scattered flagstones and volunteer plants. Reuse the existing RGBA mask
//! and the single harvest mesh, not one decal or material per doorway.
use super::{Lot, MeshBuilder, Paint, is_water};
use crate::battlefield::ground_height;
use bevy::prelude::*;

pub(super) fn arcade(paint: &mut Paint, a: Lot, b: Lot) {
    let delta = b.centre - a.centre;
    let len = delta.length();
    let axis = delta / len;
    let start = a.centre + a.front * 1.24;
    let end = start + delta;
    paint.brush(start, end, 2.16, |p| {
        let along = (p - start).dot(axis).clamp(0., len);
        let wear = 0.09 * (p.x * 4.5 + p.y * 3.7).sin() + 0.075 * (p.x * 1.9 - p.y * 3.7).cos();
        // Traffic fans out at the arch, then returns to the foot of
        // each pier. A scuffed outer edge transitions to bare loam.
        let gate = (1. - (along - len * 0.5).abs() * 0.58).max(0.);
        let swell = gate * gate;
        let apron = start + axis * along + a.front * (0.34 * swell + wear * 0.48);
        let d = p.distance(apron) + wear;
        let base = (1.25 - d / (0.73 + 0.43 * swell)).clamp(0., 1.);
        let stone = (0.97 + 0.26 * gate - d / (0.46 + 0.39 * swell)).clamp(0., 1.);
        Vec4::new(base, stone, 0., 0.)
    });
}

pub(super) fn weather(paint: &mut Paint, lots: &[Lot]) {
    for &lot in lots
        .iter()
        .filter(|l| l.plot.street() && l.complete && l.connects())
    {
        paint.stamp(
            super::stamps::Key::Weather(lot.root, lot.door_milli),
            lot.centre - lot.half,
            lot.centre + lot.half,
            1.3,
            |p| {
                let q = lot.local(p);
                let walk = (1.
                    - Vec2::new((q.x + lot.door_x()) * 0.91, q.y - lot.plot.half.y - 0.18)
                        .length())
                .max(0.);
                ground(lot, p, lot.distance(p), walk)
            },
        );
    }
}

fn ground(lot: Lot, p: Vec2, d: f32, walk: f32) -> Vec4 {
    let mut mask = Vec4::ZERO;
    let weather = 0.075 * (p.x * 7.3 + p.y * 3.1).sin() + 0.064 * (p.y * 5.2 - p.x).cos();
    let edge = (d + weather).max(0.);
    // Deep, narrow contact in the drip line and a softer halo of damp earth.
    let drip = (1.07 - edge * 2.93).max(0.);
    let damp = (1. - edge * 1.26).max(0.);
    mask.z = (drip * 0.83 + damp * 0.4).min(1.);
    let front = lot.local(p).y > 0.;
    let scatter = damp * (0.39 + weather * 1.15);
    mask.x = mask.x.max(scatter);
    if front && !lot.plot.field() {
        let landing = (walk * 1.65).min(1.);
        mask.y = mask
            .y
            .max(landing * if lot.plot.civic() { 0.98 } else { 0.64 });
        mask.x = mask.x.max(landing);
    }
    mask
}

// Low warm limestone shards. Bottom is buried so a shallow slope cannot
// leave an air gap. Keep the top winding upward even on the reverse face.
fn flag(out: &mut MeshBuilder, centre: Vec3, side: Vec2, w: f32, d: f32, tint: f32) {
    let u = Vec3::new(side.x, 0., side.y) * w;
    let v = Vec3::new(-side.y, 0., side.x) * d;
    let top = [
        centre - u - v,
        centre - u + v * 0.82,
        centre + u * 0.9 + v,
        centre + u - v * 0.88,
    ];
    let colour = Vec3::new(0.636, 0.572, 0.473) * tint;
    out.quad(top[0], top[1], top[2], top[3], colour);
    for i in 0..4 {
        let (a, b) = (top[i], top[(i + 1) % 4]);
        out.quad(b, a, a - Vec3::Y * 0.13, b - Vec3::Y * 0.13, colour * 0.71);
    }
}

// A loose piece of split limestone has one blunt heel and one chipped
// tip. Let the bevel disappear into the turf instead of putting another
// bright square paving tile beside every shrub.
fn spall(out: &mut MeshBuilder, base: Vec3, side: Vec2, size: f32, roll: f32) {
    let axis = side.rotate(Vec2::from_angle(2.54 * roll - 1.17));
    let length = Vec3::new(axis.x, 0., axis.y) * (0.073 + 0.051 * size);
    let across = Vec3::new(-axis.y, 0., axis.x) * (0.077 - 0.031 * roll);
    let centre = base + Vec3::Y * (0.013 + 0.021 * roll);
    let edge = [
        -length * 0.89 - across * 0.61,
        across * (0.65 + 0.34 * size) - length * 0.39,
        length * 0.54 + across * 0.64,
        length * 0.97 - across * (0.28 + 0.47 * roll),
    ];
    let top = edge.map(|v| centre + v + Vec3::Y * (0.08 * v.x - 0.041 * v.z));
    let toe = edge.map(|v| base + v * 1.69 - Vec3::Y * 0.062);
    let hue = Vec3::new(0.51, 0.481, 0.417) * (0.89 + 0.19 * roll);
    out.quad(top[0], top[1], top[2], top[3], hue);
    for i in 0..4 {
        let j = (i + 1) % 4;
        out.quad(top[j], top[i], toe[i], toe[j], hue * 0.78);
    }
}

// Run the first course under the sill. The lower course is broken into
// offset stones, almost flush with the street where carts roll over it.
fn stoop(out: &mut MeshBuilder, lot: Lot, paint: &Paint, seed: f32) {
    let dir = lot.front;
    let side = dir.perp();
    let sill = lot.centre + dir * lot.plot.half.y;
    let flare = 0.072 * seed.sin();
    let top = ground_height(paint.map, lot.centre.x, lot.centre.y);
    let ashlar = Vec3::new(0.785, 0.68, 0.534);
    for (i, row) in [
        &[-0.67, -0.22, 0.26, 0.67][..],
        &[-0.79, -0.42, 0.06, 0.47, 0.79][..],
    ]
    .into_iter()
    .enumerate()
    {
        for (j, x) in row.windows(2).enumerate() {
            let wear = (seed + 7.72 * j as f32 + 4. * i as f32).sin();
            let (near, far, lift) = if i == 0 {
                (-0.086, 0.143, 0.081)
            } else {
                (0.136, 0.317 + wear * 0.045 + flare, 0.032)
            };
            let point = |u: f32, v: f32| {
                let p = sill + side * (u + v * flare) + dir * v;
                let h = ground_height(paint.map, p.x, p.y);
                (p.min_element() > 0.
                    && p.x < paint.map.width as f32
                    && p.y < paint.map.height as f32
                    && !is_water(
                        paint.map.terrain[p.y as usize * paint.map.width as usize + p.x as usize],
                    )
                    && (h - top).abs() < 0.095)
                    .then(|| Vec3::new(p.x, h + lift + wear * 0.005, p.y))
            };
            let [Some(a), Some(b), Some(c), Some(d)] = [
                point(x[0] + 0.006, near),
                point(x[1] - 0.006, near),
                point(x[1] - 0.008, far),
                point(x[0] + 0.014, far - 0.02),
            ] else {
                continue;
            };
            let colour = ashlar * (0.96 + wear * 0.085 - 0.092 * i as f32);
            out.quad(a, b, c, d, colour);
            for (u, v) in [(b, c), (c, d), (d, a)] {
                out.quad(v, u, u - Vec3::Y * 0.11, v - Vec3::Y * 0.11, colour * 0.68);
            }
        }
    }
}

// The stone channel gates at most 28 patches. Their exact occupancy
// is enough to know if a road change invalidates this plot's geometry.
pub(super) fn edge(lot: Lot, paint: &Paint, mut batch: Option<&mut MeshBuilder>) -> u32 {
    if !lot.plot.street() || !lot.complete || !lot.connects() || lot.plot.field() {
        return 0;
    }
    let mut mask = 0;
    let seed = lot.centre.dot(Vec2::new(17.39, 81.77));
    let noise = |i: usize| ((seed + i as f32 * 73.17).sin() * 1597.33).fract().abs();
    for (j, dir) in [lot.front, lot.front.perp(), -lot.front, -lot.front.perp()]
        .into_iter()
        .enumerate()
    {
        if j == 0 && lot.plot.ward && lot.plot.role == "granary" {
            if let Some(out) = batch.as_deref_mut() {
                stoop(out, lot, paint, seed);
            }
            continue;
        }
        // The side garden or working counter already articulates this edge.
        // Keep its soil and stones inside the plinth, not in the alley.
        if j == 3 && lot.plot.role == "house" {
            continue;
        }
        let side = dir.perp();
        let width = side.abs().dot(lot.half);
        let depth = dir.abs().dot(lot.half);
        let doorstep = j == 0 && lot.door_milli != 0;
        for i in 0..7 {
            let n = j * 40 + i * 5;
            let step = j == 0 && (2..=4).contains(&i);
            if !step && noise(n) < 0.5 {
                continue;
            }
            // Three worn stones on the actual door axis. Leave room on
            // both sides for the jambs and keep the right-hand stall clear.
            let mut x = (i as f32 - 3.) * width / 3.7;
            if doorstep {
                if step {
                    x = (i as f32 - 3.) * 0.17 - lot.door_x();
                } else if (x + lot.door_x()).abs() < 0.48 {
                    continue;
                }
            }
            let r = noise(n + 1);
            let p = lot.centre + side * x + dir * (depth + if step { 0.046 } else { r * 0.2 });
            if p.min_element() < 0.3
                || p.x + 0.3 >= paint.map.width as f32
                || p.y + 0.3 >= paint.map.height as f32
                || is_water(
                    paint.map.terrain[p.y as usize * paint.map.width as usize + p.x as usize],
                )
            {
                continue;
            }
            if !step && paint.texel(p)[1] >= 92 {
                continue;
            }
            mask |= 1 << (j * 7 + i);
            let Some(out) = batch.as_deref_mut() else {
                continue;
            };
            let h = ground_height(paint.map, p.x, p.y);
            let base = Vec3::new(p.x, h, p.y);
            if step {
                flag(
                    out,
                    base + Vec3::Y * (0.021 + r * 0.016),
                    side,
                    if doorstep {
                        0.083
                    } else {
                        (width * 0.126).min(0.23)
                    },
                    0.12 + 0.139 * noise(n + 2),
                    0.69 + noise(n + 3) * 0.19,
                );
            } else {
                let s = noise(n + 2);
                if s > 0.63 {
                    spall(out, base, side, noise(n + 4), r);
                } else {
                    // Short rosettes tuck under the eaves. Share the orchard's
                    // cutout batch: four triangles, not six opaque spears.
                    let spread = 0.093 + 0.116 * s + 0.032 * r;
                    let height = 0.065 + 0.067 * noise(n + 3);
                    let column = if s > 0.18 || j == 0 {
                        0
                    } else if r > 0.6 {
                        3
                    } else {
                        2
                    };
                    out.leaves(
                        base + Vec3::Y * (height * 0.71),
                        Vec3::new(spread, height, spread * 0.89),
                        r * 5.2,
                        column,
                        0.56 + 0.28 * noise(n + 4),
                    );
                }
            }
        }
    }
    mask
}
