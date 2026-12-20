//! Three bands use different silhouettes: low wet cobbles, bowed reeds, and
//! grey-green sprays on the drier bank. All surfaces share the bank mesh.
use super::{MeshBuilder, Stream, lift};
use bevy::prelude::*;
use std::f32::consts::TAU;

// The broadest part sits just above the silt, not up at the crown. A
// water-facing bevel stays dark where the current has washed the rock.
pub(super) fn cobble(out: &mut MeshBuilder, rng: &mut Stream, at: Vec3, side: Vec2, r: f32) {
    let slate = Vec3::new(0.4, 0.43, 0.42);
    let sand = Vec3::new(0.72, 0.64, 0.51);
    let tone = slate.lerp(sand, rng.range(0.05, 0.95));
    let long = side.rotate(Vec2::from_angle(rng.range(-0.43, 0.43)));
    let narrow = long.perp() * rng.range(0.52, 0.81);
    let height = rng.range(0.29, 0.52);
    let shift = rng.arc() * 0.17;
    let phase = rng.range(0., TAU);
    let ring: [(Vec3, Vec3, Vec3); 5] = std::array::from_fn(|i| {
        let theta = phase + TAU * (i as f32 + rng.range(-0.11, 0.11)) / 5.;
        let p = (long * theta.cos() + narrow * theta.sin()) * rng.range(0.82, 1.08);
        let cap = p * rng.range(0.36, 0.68) + shift;
        let slope = p.dot(side.perp());
        (
            at + lift(cap, height + 0.24 * cap.dot(side.perp())) * r,
            at + lift(p, 0.06 + 0.45 * slope) * r,
            at + lift(p * 0.84, -0.65 + 0.39 * slope) * r,
        )
    });
    // The top is a polygon on a tilted plane. No radiating triangular spikes.
    for i in 1..4 {
        out.tri(ring[0].0, ring[i + 1].0, ring[i].0, tone);
    }
    for i in 0..5 {
        let (a, b, c) = ring[i];
        let (d, e, f) = ring[(i + 1) % 5];
        out.quad(a, d, e, b, tone * rng.range(0.72, 0.92));
        out.quad(b, e, f, c, tone * 0.51);
    }
}

// A tight ribbon bundle. Only a few narrow upper leaves catch light;
// the root remains dark and the seed sheath is smaller than a grain ear.
pub(super) fn sedge(out: &mut MeshBuilder, rng: &mut Stream, at: Vec3, flow: Vec2, h: f32) {
    let hue = Vec3::new(0.22, 0.33, 0.14).lerp(Vec3::new(0.49, 0.48, 0.19), rng.range(0., 0.81));
    let phase = rng.range(0., TAU);
    for i in 0..14 {
        let dir = Vec2::from_angle(phase + 2.4 * i as f32);
        let reach = rng.range(0.14, 0.72);
        let base = at + lift(dir * rng.range(0.01, 0.12), 0.);
        let lean = (dir * reach + flow * 0.23) * h;
        let width = lift(dir.perp() * rng.range(0.012, 0.027), 0.);
        let mid = base + lift(lean * 0.42, (0.75 - reach * 0.48) * h);
        let tip = base + lift(lean, (1.14 - reach * 1.12) * h);
        let colour = hue * rng.range(0.79, 1.05);
        out.quad(
            base - width * 0.57,
            base + width * 0.57,
            mid + width,
            mid - width,
            colour * 0.72,
        );
        out.tri(mid - width, mid + width, tip, colour);
    }
    if h > 0.45 {
        let lean = flow * 0.26 + flow.perp() * rng.range(-0.26, 0.26);
        let top = at + lift(lean, rng.range(1.04, 1.23)) * h;
        let neck = at.lerp(top, 0.81);
        let edge = lift(flow.perp() + flow * 0.44, 0.) * 0.009;
        out.quad(at - edge, at + edge, neck + edge, neck - edge, hue);
        let w = edge * 1.87;
        out.quad(
            neck - w,
            neck + w,
            top + edge,
            top - edge,
            Vec3::new(0.66, 0.49, 0.24),
        );
    }
}

// A cluster of low willow shoots. Bent stems are solid at eye level;
// individual leaves and flower heads come from the shared garden sheet.
pub(super) fn spray(
    out: &mut MeshBuilder,
    rng: &mut Stream,
    at: Vec3,
    flow: Vec2,
    h: f32,
    bloom: bool,
) {
    let green = Vec3::new(0.235, 0.317, 0.147);
    let phase = rng.range(0., TAU);
    for i in 0..6 {
        let dir = Vec2::from_angle(phase + 2.4 * i as f32);
        let mass = if i == 0 { 1. } else { rng.range(0.44, 0.79) };
        let reach = dir * (0.8 - 0.69 * mass) + flow * 0.1;
        let tip = at + lift(reach, mass * 0.67) * h;
        let bend = at.lerp(tip, 0.63) + Vec3::Y * h * 0.083;
        let w = lift(dir.perp(), 0.) * 0.012;
        out.quad(at - w, at + w, bend + w, bend - w, green * 0.62);
        out.quad(bend - w, bend + w, tip + w, tip - w, green);
        let hue = if bloom && i == 0 {
            2
        } else if i == 1 || i == 3 {
            3
        } else {
            0
        };
        out.leaves(
            tip,
            Vec3::new(0.43, 0.59, 0.46) * h * mass,
            phase + 0.79 * i as f32,
            hue,
            rng.range(0.79, 1.12),
        );
        for j in 0..3 {
            let side = Vec2::from_angle(phase + 0.96 * i as f32 + 2.1 * j as f32);
            let end = tip + lift(side, rng.range(-0.64, 0.79)) * h * 0.28;
            let centre = tip.lerp(end, 0.47);
            let edge = lift(side.perp(), -0.18) * h * 0.059;
            out.quad(
                tip,
                centre + edge,
                end,
                centre - edge,
                green * (0.94 + 0.21 * mass),
            );
        }
    }
}
