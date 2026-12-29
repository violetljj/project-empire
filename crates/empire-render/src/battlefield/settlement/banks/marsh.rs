//! Three bands use different silhouettes: low wet cobbles, bowed reeds, and
//! grey-green sprays on the drier bank. All surfaces share the bank mesh.
use super::{MeshBuilder, Stream, lift};
use bevy::prelude::*;
use std::f32::consts::TAU;

const LARGE_SIDES: usize = 6;
const LARGE_RINGS: usize = 3;
// Two triangles per side between successive rings and one for the cap.
pub(super) const MAX_COBBLE_TRIS: usize = LARGE_SIDES * (2 * (LARGE_RINGS - 1) + 1);

// The broadest part sits just above the silt, not up at the crown. A
// water-facing bevel stays dark where the current has washed the rock.
pub(super) fn cobble(out: &mut MeshBuilder, rng: &mut Stream, at: Vec3, side: Vec2, r: f32) {
    let slate = Vec3::new(0.198, 0.226, 0.239);
    let sand = Vec3::new(0.48, 0.381, 0.272);
    let tone = slate.lerp(sand, rng.range(0.05, 0.95));
    let long = side.rotate(Vec2::from_angle(rng.range(-0.43, 0.43)));
    let narrow = long.perp() * rng.range(0.52, 0.81);
    let height = rng.range(0.32, 0.57);
    let shift = rng.arc() * 0.14;
    let phase = rng.range(0., TAU);
    // Keep the original number and order of stream samples. The ripple
    // at a distant reed should not depend on how many faces a stone has.
    let wear: [(f32, f32, f32); 5] = std::array::from_fn(|_| {
        (
            rng.range(-0.11, 0.11),
            rng.range(0.82, 1.08),
            rng.range(0.36, 0.68),
        )
    });
    let burnish: [f32; 5] = std::array::from_fn(|_| rng.range(0.83, 1.12));
    let cap = (at + lift(shift, height * 1.09) * r, tone * 1.097);
    let cut = |i: usize, j: usize, n: f32| {
        let (phase_shift, width, top) = wear[i % 5];
        let theta = phase + TAU * (i as f32 + phase_shift) / n;
        let arm = (long * theta.cos() + narrow * theta.sin()) * width;
        let (v, y, c) = match j {
            0 => (arm * 0.84, -0.65, 0.21),
            1 => (arm, 0.038, 0.61),
            _ => (arm * top + shift, height * 0.89, 1.),
        };
        let bank = v.dot(side.perp());
        let p = at + lift(v, y + 0.32 * bank) * r;
        (p, tone * (c * burnish[i % 5] + 0.079 * bank))
    };
    // Share the wet lip's normals, but let the cut run onto the dry
    // shoulder. Two rings on thumbnail stones, three on the larger ones.
    if r > 0.27 {
        out.surface::<LARGE_SIDES>(LARGE_RINGS, true, Some(cap), |i, j| {
            cut(i, j, LARGE_SIDES as f32)
        });
    } else {
        out.surface::<5>(2, true, Some(cap), |i, j| cut(i, 2 * j, 5.));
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
