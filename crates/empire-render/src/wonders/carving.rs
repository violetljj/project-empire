//! Local carving primitives. Rings wind in XZ, with directed segments
//! following the same convention about their own axis. Pigments are linear.
use super::Kit;
use bevy::prelude::*;
use std::f32::consts::{FRAC_PI_2, TAU};

pub(super) const OAK: Vec3 = Vec3::new(0.165, 0.072, 0.029);
pub(super) const CUT: Vec3 = Vec3::new(0.36, 0.178, 0.076);
pub(super) const INK: Vec3 = Vec3::new(0.036, 0.036, 0.035);
pub(super) const OXIDE: Vec3 = Vec3::new(0.081, 0.209, 0.19);
pub(super) const BRASS: Vec3 = Vec3::new(0.62, 0.32, 0.073);
pub(super) const FLAX: Vec3 = Vec3::new(0.75, 0.57, 0.324);
pub(super) const SLATE: Vec3 = Vec3::new(0.234, 0.272, 0.282);

pub(super) fn join<const N: usize>(k: &mut Kit, a: [Vec3; N], b: [Vec3; N], c: Vec3) {
    for i in 0..N {
        let j = (i + 1) % N;
        let gain = [1.0, 0.89, 1.045, 0.95, 1.06, 0.97, 0.92][i % 7];
        quad(k, [a[i], b[i], b[j], a[j]], c * gain);
    }
}

pub(super) fn quad(k: &mut Kit, p: [Vec3; 4], c: Vec3) {
    k.face(&p.map(|v| v.to_array()), c.to_array());
}

pub(super) fn bar(k: &mut Kit, a: Vec3, b: Vec3, w: f32, c: Vec3) {
    k.beam(a.to_array(), b.to_array(), w, w, c.to_array());
}

// A regular drum with uneven illumination, usable for an axle, a
// chamfered coin, the taper of a broken branch or a single round rivet.
pub(super) fn spindle(k: &mut Kit, a: Vec3, b: Vec3, r: f32, s: f32, c: Vec3) {
    let Some(axis) = (b - a).try_normalize() else {
        return;
    };
    let x = axis.any_orthonormal_vector();
    let z = x.cross(axis);
    let around: [Vec3; 10] = std::array::from_fn(|i| {
        let (sn, cs) = (TAU * i as f32 / 10.).sin_cos();
        x * cs + z * sn
    });
    let lo = around.map(|v| a + v * r);
    let mut hi = around.map(|v| b + v * s);
    join(k, lo, hi, c);
    k.face(&lo.map(|v| v.to_array()), (c * 0.88).to_array());
    hi.reverse();
    k.face(&hi.map(|v| v.to_array()), (c * 1.1).to_array());
}

pub(super) fn oval(k: &mut Kit, p: Vec3, r: Vec3, c: Vec3) {
    const N: usize = 9;
    let ring = |i: f32| {
        let (h, s) = (i * FRAC_PI_2 / 3.).sin_cos();
        std::array::from_fn::<_, N, _>(|j| {
            let (z, x) = (TAU * j as f32 / N as f32).sin_cos();
            p + r * Vec3::new(s.max(0.) * x, h, s.max(0.) * z)
        })
    };
    let mut lo = ring(-3.);
    for i in -2..=3 {
        let hi = ring(i as f32);
        join(k, lo, hi, c * (0.94 + i as f32 * 0.039));
        lo = hi;
    }
}

// Chipped corners and lighter lips make the block readable at a raking angle.
pub(super) fn ashlar(k: &mut Kit, p: Vec3, size: Vec3, c: Vec3) {
    let h = size * 0.5;
    let e = (h.min_element() * 0.28).min(0.067);
    let ring = |y: f32, b: f32| {
        let x = h.x - b;
        let z = h.z - b;
        let a = e * 1.08;
        [
            (-x + a, -z),
            (x - a * 1.3, -z),
            (x, -z + a),
            (x, z - a * 0.9),
            (x - a, z),
            (-x + a * 1.4, z),
            (-x, z - a * 1.5),
            (-x, -z + a),
        ]
        .map(|(u, v)| p + Vec3::new(u, y, v))
    };
    let base = ring(-h.y, e * 0.62);
    let low = ring(-h.y + e, 0.);
    let high = ring(h.y - e, 0.);
    let mut cap = ring(h.y, e);
    join(k, base, low, c * 0.73);
    join(k, low, high, c);
    join(k, high, cap, c * 1.15);
    cap.reverse();
    k.face(&cap.map(|v| v.to_array()), (c * 1.07).to_array());
    k.face(&base.map(|v| v.to_array()), (c * 0.68).to_array());
}

pub(super) fn ring(k: &mut Kit, p: Vec3, r: f32, w: f32, c: Vec3) {
    let point = |i| {
        let (y, x) = (TAU * i as f32 / 20.).sin_cos();
        p + Vec3::new(x * r, y * r, 0.)
    };
    for i in 0..20 {
        bar(k, point(i), point(i + 1), w, c * (0.91 + 0.05 * (i % 4) as f32));
    }
}

pub(super) fn twist(k: &mut Kit, start: Vec3, end: Vec3, r: f32, c: Vec3) {
    let axis = (end - start).normalize_or(Vec3::Y);
    let a = axis.any_orthonormal_vector();
    let b = a.cross(axis);
    let mut p = start;
    for i in 0..=28 {
        let u = i as f32 / 28.;
        let (s, t) = (3.6 * TAU * u).sin_cos();
        let q = start.lerp(end, u) + (a * s + b * t) * r;
        if i > 0 {
            bar(k, p, q, 0.33 * r, c);
        }
        p = q;
    }
}
