//! A natural arch eroded through the back mesa. The air beneath the
//! lintel is actual empty space. It never crosses a pass or changes nav.
use super::{Bed, ELEVATION_STEP, Quarry, Ridge, Rng, Spine, cut::Corner};
use bevy::prelude::*;
use std::f32::consts::{PI, TAU};

pub(super) fn choose(s: &Spine, r: &Ridge) -> Option<f32> {
    let across = Vec2::new(1., -1.).normalize();
    // A feature nearly edge-on becomes an awkward spike. Look for the
    // stretch with the most projected width before drilling the window.
    let mut best = None;
    let mut span = 4.75;
    for i in 0..9 {
        let t = 5.33 + (s.span - 10.66) * i as f32 / 8.;
        let left = s.sample(t - 4.9);
        let right = s.sample(t + 4.9);
        let width = across.dot(right - left).abs();
        if width > span && (-10..=10).all(|j| r.tile(s.sample(t + 0.5 * j as f32))) {
            best = Some(t);
            span = width;
        }
    }
    best
}

fn oxide(y: f32, shift: f32) -> Vec3 {
    let rust = Vec3::new(0.45, 0.125, 0.074);
    let buff = Vec3::new(1.07, 0.766, 0.37);
    let layer = y + 0.42 * shift;
    let burn = (0.51 + 0.28 * (layer * 2.2).cos() + 0.16 * (layer * 11.).sin()).clamp(0., 1.);
    rust.lerp(buff, burn)
}

pub(super) fn open(s: &Spine, r: &Ridge, rng: &mut Rng, out: &mut Quarry, station: f32) {
    let base = r.level as f32 * ELEVATION_STEP;
    let rise = 5.34;
    let span = 4.69;
    const N: usize = 20;
    let mut prev = [Corner {
        at: Vec3::ZERO,
        tint: Vec3::ZERO,
    }; N];
    for k in 0..=28 {
        let t = k as f32 / 28.;
        let (up, along) = (t * PI).sin_cos();
        let run = station - span * along;
        let middle = s.sample(run);
        if !r.tile(middle) {
            return;
        }
        let axis = s.tangent(run);
        // A harder cap sits on softer, undercut red beds. Vary each
        // fracture along the strike, not across the whole silhouette.
        let offset = -0.56 * along + 0.19 * (14.8 * t).sin();
        let split = if matches!(k, 8 | 17 | 23) { -0.34 } else { 0. };
        let thickness = (0.76 + 0.43 * t + 1.11 * (1. - up)) * rng.range(0.88, 1.16);
        let depth = 0.89 + 0.41 * along * along + 0.31 * (7.7 * t).sin();
        let h = base + rise * up + up * offset;
        let mut ring = prev;
        for (i, point) in ring.iter_mut().enumerate() {
            let (v, w) = (i as f32 * TAU / N as f32).sin_cos();
            let corrugation = if i % 5 == 0 { 0.82 } else { 1. };
            let shape = |f: f32| f.signum() * f.abs().powf(0.63);
            let bump = shape(v) * thickness;
            let side = shape(w) * depth * rng.range(0.9, 1.08) * corrugation;
            let p = middle + r.limit(middle, axis.perp() * side - axis * (along * bump));
            let crown = base + 6.36 + 0.68 * offset + split + 0.23 * (t * 39.).sin();
            let carved = h + up * bump + rng.range(-0.095, 0.095);
            let y = carved + (crown - carved) * up.powi(2) * v.max(0.).sqrt();
            // On the descending leg these faces are almost vertical:
            // the cap weathers away to the same red as the pier.
            let sky = (0.5 + 0.5 * v).powi(2) * (0.15 + 0.85 * up.powi(3));
            let pigment = oxide(y, t) * (0.53 + 0.45 * sky);
            let tint = pigment.lerp(Vec3::new(1.22, 0.97, 0.72), sky * 0.41);
            *point = Corner {
                at: Vec3::new(p.x, y, p.y),
                tint,
            };
        }
        if k != 0 {
            for i in 0..N {
                let j = (i + 1) % N;
                let shade = if matches!(k, 9 | 17 | 23) { 0.89 } else { 1. };
                out.panel([prev[i], ring[i], ring[j], prev[j]], shade);
            }
        }
        prev = ring;
    }
    for side in [-1., 1.] {
        let u = station + side * span;
        let p = s.sample(u);
        let axis = s.tangent(u);
        let size = Vec2::new(2.14, 2.36);
        let h = base + if side > 0. { 5.12 } else { 3.22 };
        out.sculpt(
            r,
            rng,
            Bed {
                origin: p,
                dir: axis,
                size,
                height: h,
                lean: 0.1 * axis,
            },
        );
        if side > 0. {
            cap(out, r, rng, p, axis, size * 0.87, h);
        }
        for j in 0..4 {
            let q = p + r.limit(
                p,
                axis * (side * rng.range(0.42, 2.69)) + axis.perp() * rng.range(-1.67, 1.67),
            ) * 0.91;
            let h = h - 0.34 * j as f32 + rng.range(-0.83, 0.37);
            out.sculpt(
                r,
                rng,
                Bed {
                    origin: q,
                    dir: axis,
                    size: Vec2::new(1.3, 1.06),
                    height: h,
                    lean: axis * -0.24,
                },
            );
        }
    }
}

// Hard strata overhang a softer neck. A cross-joint carries right through
// the crown: two thin incisions, not a smooth ivory disc on a red cylinder.
pub(super) fn cap(out: &mut Quarry, r: &Ridge, rng: &mut Rng, p: Vec2, axis: Vec2, size: Vec2, h: f32) {
    const N: usize = 15;
    const K: usize = N + 4;
    let phase = p.dot(Vec2::new(0.717, -1.44));
    let mut joints = [(Vec2::ZERO, 0., 0.); K];
    let mut count = 0;
    for i in 0..N {
        // Adding the two short returns must not reroll any neighbouring
        // buttes or shrubs. Keep the original two draws per station.
        let angle = (i as f32 + rng.range(-0.23, 0.23)) * TAU / N as f32 + phase;
        let width = rng.range(0.76, 1.148);
        let shoulders: &[(f32, f32)] = if i == 0 || i == N / 2 {
            &[(-0.093, 0.), (0., 1.), (0.079, 0.)]
        } else {
            &[(0., 0.)]
        };
        for &(jitter, split) in shoulders {
            let (s, c) = (angle + jitter).sin_cos();
            let spur = axis * c * size.x + axis.perp() * s * size.y;
            let dip = 0.113 * (4.86 * angle).sin() - 0.071 * (3.31 * angle).cos();
            joints[count] = (spur * width, dip, split);
            count += 1;
        }
    }
    let mut prev = [Corner { at: Vec3::ZERO, tint: Vec3::ZERO }; K];
    for (k, (dy, scale, shade)) in [
        (-1.34_f32, 0.678, 0.55),
        (-0.78, 0.854, 0.69),
        (-0.42, 0.874, 0.85),
        (-0.267, 0.783, 0.62),
        (-0.106, 0.979, 0.82),
        (0.086, 0.942, 0.93),
        (0.327, 0.677, 1.02),
        (0.401, 0.352, 0.96),
    ]
    .into_iter()
    .enumerate()
    {
        let mut ring = prev;
        for (i, &(ray, dip, split)) in joints.iter().enumerate() {
            // A hard band survives on the lee side. Shear the upper
            // courses across the softer column, not two concentric lids.
            let side = (axis.perp_dot(ray) / size.y.max(0.001)).clamp(-1., 1.);
            let missing = ((side + 0.21) * 1.09).clamp(0., 1.);
            let blade = (1. - dy.abs() * 1.96).max(0.);
            let radius = scale - 0.23 * split - 0.243 * blade * missing
                + 0.53 * dip * (k as f32 * 1.47 + phase).cos();
            let run = ray * radius + axis * ((dy + 0.126).max(0.) * 0.33);
            let delta = r.limit(p, run);
            let pos = p + delta;
            let land = delta.dot(axis) * 0.249 - delta.perp_dot(axis) * 0.13;
            let y = h + dy + land + dip * scale - split * (0.097 + 0.128 * scale);
            let rind = (0.12 + (dy + dip) * 1.16 + land * 0.61 - 0.24 * missing - 0.54 * split).clamp(0., 0.74);
            let tone = oxide(y, pos.x * 0.1).lerp(Vec3::new(1.043, 0.69, 0.31), rind);
            ring[i] = Corner {
                at: Vec3::new(pos.x, y, pos.y),
                tint: tone * (shade + 0.91 * dip - 0.347 * split),
            };
        }
        if k > 0 {
            for i in 0..K {
                let j = (i + 1) % K;
                out.panel([prev[i], ring[i], ring[j], prev[j]], 0.965);
            }
        }
        prev = ring;
    }
    // The floor of the cleft sits above the inner core. End the faces at
    // one buried point, rather than sending a row of zero-area quads to QC.
    let centre = Corner {
        at: Vec3::new(p.x, h + 0.276, p.y),
        tint: oxide(h + 0.18, 0.1 * p.x) * 0.86,
    };
    for i in 0..K {
        out.face(prev[i], centre, prev[(i + 1) % K], 1.);
    }
}
