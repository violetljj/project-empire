//! Local carving primitives. Rings wind in XZ, with directed segments
//! following the same convention about their own axis. Pigments are linear.
use super::Kit;
use bevy::prelude::*;
use std::f32::consts::TAU;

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

// A turned axle, a chamfered coin or a single round rivet.
pub(super) fn spindle(k: &mut Kit, a: Vec3, b: Vec3, r: f32, s: f32, c: Vec3) {
    k.dowel(a, b, r, s, c);
}

pub(super) fn oval(k: &mut Kit, p: Vec3, r: Vec3, c: Vec3) {
    k.cabochon(p, r, c);
}

pub(super) use crate::architecture::masonry::{ashlar, mortar};

pub(super) fn ring(k: &mut Kit, p: Vec3, r: f32, w: f32, c: Vec3) {
    k.hoop(p, r, w, c);
}

/// One continuous rounded section per bend, rather than separate
/// butt-ended boxes. The guide fixes the lay even on the straight runs.
pub(super) fn cord(k: &mut Kit, spans: usize, guide: Vec3, radius: f32, dye: Vec3, path: impl Fn(f32) -> Vec3) {
    let mut previous = None;
    let step = 1. / spans as f32;
    for i in 0..=spans {
        let t = i as f32 / spans as f32;
        let p = path(t);
        let tangent = (path((t + step).min(1.)) - path((t - step).max(0.))).normalize_or(Vec3::X);
        let a = (guide - tangent * tangent.dot(guide)).normalize_or(tangent.any_orthonormal_vector());
        let b = a.cross(tangent);
        let rim: [_; 5] = std::array::from_fn(|j| {
            let (s, c) = (TAU * j as f32 / 5.).sin_cos();
            p + (a * c + b * s) * radius
        });
        let twill = std::array::from_fn(|j| dye * (0.934 + 0.11 * (3.9 * i as f32 + 2.51 * j as f32).cos()));
        let linen = |turn: f32| {
            let curl = (t * 13. + turn * TAU).sin();
            [0.026 + t * 0.448, 0.037 + turn * 0.426 + curl * 0.009]
        };
        previous = Some(k.cambium(rim, tangent, 0., twill, linen, previous));
    }
}

pub(super) fn twist(k: &mut Kit, start: Vec3, end: Vec3, r: f32, c: Vec3) {
    let axis = (end - start).normalize_or(Vec3::Y);
    let a = axis.any_orthonormal_vector();
    let b = a.cross(axis);
    cord(k, 32, axis, 0.18 * r, c, |u| {
        let (s, t) = (3.6 * TAU * u).sin_cos();
        let tuck = 0.87 + 0.13 * (u * (1. - u) * 31.).min(1.);
        start.lerp(end, u) + (a * s + b * t) * (r * tuck)
    });
}

// Broken bedrock, from the heel of a cedar to the load in the bucket.
pub(super) fn spall(k: &mut Kit, centre: Vec3, span: Vec3, seed: f32, ink: Vec3) {
    let point = |i: usize| {
        let a = seed + TAU * (i % 6) as f32 / 6.;
        let h = (a * 3. + 0.7 * seed).sin();
        Vec3::new(a.cos() * (0.82 + 0.14 * h), 0.32 * h, a.sin())
    };
    let face = |y: f32, r: f32| {
        std::array::from_fn::<_, 6, _>(|i| {
            let axis = point(i);
            centre + span * (axis * r + Vec3::new(0.233 * y, y, 0.134 * y))
        })
    };
    let base = face(-0.91, 0.61);
    let waist = face(0.116, 1.);
    let mut top = face(0.67, 0.744);
    mortar(k, base, waist, ink * 0.73);
    mortar(k, waist, top, ink);
    top.reverse();
    k.hewn(&top.map(|p| p.to_array()), (ink * 1.3).to_array());
}
