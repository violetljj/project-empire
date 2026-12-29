//! Tabletop debris. Low and broken silhouettes, never upright banners,
//! intact carts or piles of resources. Use linear albedos in the same
//! palette as the joinery, with bare end grain at the split in each haft.
use super::Find;
use crate::architecture::Kit;
use bevy::mesh::VertexAttributeValues;
use bevy::prelude::*;
use std::f32::consts::TAU;

mod gear;
mod standard;
mod wheels;

type Rgb = [f32; 3];
type P = [f32; 3];
const IRON: Rgb = [0.074, 0.077, 0.073];
const STEEL: Rgb = [0.34, 0.35, 0.32];
const EDGE: Rgb = [0.64, 0.62, 0.51];
const GOLD: Rgb = [0.56, 0.307, 0.072];
const WOOD: Rgb = [0.17, 0.074, 0.028];
const SPLIT: Rgb = [0.371, 0.214, 0.086];
const DARK: Rgb = [0.074, 0.039, 0.019];
const CHAR: Rgb = [0.032, 0.023, 0.016];
const EARTH: Rgb = [0.141, 0.078, 0.034];

pub(super) const BREEZE: u8 = 12;

pub(super) fn sculpt(kind: Find, team: usize, breeze: u8) -> Mesh {
    let mut k = Kit::default();
    let [r, g, b, _] = crate::lab::TEAM_COLOURS[team].to_linear().to_f32_array();
    let dye = [r * 0.72 + 0.046, g * 0.69 + 0.025, b * 0.64 + 0.014];
    match kind {
        Find::Arrow => arrow(&mut k, [0., -0.01, 0.], [-0.27, 0.365, 0.06]),
        Find::Hooves => hoofbeats(&mut k),
        Find::Shot | Find::Rock => crater(&mut k, kind == Find::Shot),
        Find::Cart => wheels::cart(&mut k, dye),
        Find::Wreck | Find::Gun => wheels::wreck(&mut k, kind == Find::Gun),
        Find::Colours => standard::pole(&mut k),
        Find::Shaft | Find::Lance => gear::pike(&mut k, dye, kind == Find::Lance),
        Find::Shield => gear::shield(&mut k, dye),
        Find::Musket => gear::musket(&mut k),
        Find::Bow => gear::bow(&mut k),
    }
    let mut mesh = k.finish();
    weather(&mut mesh);
    if kind == Find::Colours {
        standard::drape(&mut mesh, breeze);
    }
    mesh
}

// Bake fine pigment breakup once in local space. Mud settles on the lower
// edges; the warm grit on upper facets stays with the weapon when it turns.
// Adjacent facets at the same point get the same stain, never a confetti
// pattern from an index-based random colour.
fn weather(mesh: &mut Mesh) {
    let Some(VertexAttributeValues::Float32x3(points)) = mesh.attribute(Mesh::ATTRIBUTE_POSITION) else {
        return;
    };
    let stains: Vec<_> = points
        .iter()
        .map(|&[x, y, z]| {
            let grain = (x * 15. + z * 153. + y * 64.).sin() * (z * 55. + x * 23.).cos();
            let soot = ((x * 11. + z * 17.).sin() + (y * 107. + x * 47.).cos()) * 0.07;
            let dust = (1. - y * 13.).clamp(0., 1.);
            (1. + grain * 0.14 + soot - 0.21 * dust, dust)
        })
        .collect();
    let Some(VertexAttributeValues::Float32x4(colours)) = mesh.attribute(Mesh::ATTRIBUTE_COLOR) else {
        return;
    };
    // Project the wear across faces in object space. Kit shades by
    // height, so identify the four alloy pigments by chromaticity.
    let uv: Vec<_> = points
        .iter()
        .zip(colours)
        .map(|(&[x, y, z], &[r, g, b, _])| {
            let metal = [IRON, STEEL, EDGE, GOLD]
                .into_iter()
                .any(|tone| Vec3::new(r, g, b).cross(Vec3::from(tone)).length_squared() < 1e-14);
            [
                0.75 + 0.224 * (x - 0.34 * y),
                (if metal { 0.75 } else { 0.25 }) + 0.209 * (z + 0.47 * y),
            ]
        })
        .collect();
    mesh.insert_attribute(Mesh::ATTRIBUTE_UV_0, uv);
    if let Some(VertexAttributeValues::Float32x4(colours)) = mesh.attribute_mut(Mesh::ATTRIBUTE_COLOR) {
        for (pixel, (gain, dust)) in colours.iter_mut().zip(stains) {
            for (c, tint) in pixel.iter_mut().zip([0.017, 0.012, 0.006]) {
                *c = (*c * gain + tint * dust).min(1.);
            }
        }
    }
}

// A flat, broken rim just under the object darkens its point of contact.
// It shares the opaque draw; avoid a full translucent decal per casualty.
fn scuff(k: &mut Kit, [x, z]: [f32; 2], r: f32, aspect: f32, ink: Rgb) {
    let rim = |i: usize| {
        let (s, c) = (TAU * i as f32 / 13.).sin_cos();
        let wobble = [0.72, 0.98, 0.83, 1., 0.66][(i % 13) % 5];
        [x + c * r * wobble, 0.002, z + aspect * s * r * wobble]
    };
    for i in 0..13 {
        k.face(
            &[rim(i), [x, 0.012, z], rim(i + 1)],
            ink.map(|v| v * (0.88 + (i % 4) as f32 * 0.056)),
        );
    }
}

fn arrow(k: &mut Kit, tip: P, nock: P) {
    let p = Vec3::from(tip);
    let d = Vec3::from(nock) - p;
    let notch = |t: f32| (p + t * d).to_array();
    k.beam(tip, nock, 0.014, 0.013, WOOD);
    k.beam(notch(0.69), notch(0.77), 0.022, 0.021, DARK);
    let side = d.cross(Vec3::X).normalize_or(Vec3::Z) * 0.025;
    let mut wing = |u: Vec3| {
        k.face(
            &[
                notch(0.75),
                (p + 0.84 * d + u).to_array(),
                (p + 0.98 * d + u * 0.86).to_array(),
                notch(0.93),
            ],
            EDGE,
        );
    };
    wing(side);
    wing(-side);
    wing(d.normalize().cross(side));
}

fn hoofbeats(k: &mut Kit) {
    // Two checks short of a full stride. Rims open towards the heel,
    // displaced sod and snapped grass spray in the direction of travel.
    for (x, z, angle) in [
        (-0.55, -0.15, -0.12),
        (-0.32, 0.16, 0.13),
        (0.15, -0.19, -0.08),
        (0.32, 0.14, 0.26),
    ] {
        let c = Vec2::new(x, z);
        let at = |t: f32, h: f32, rx: f32, rz: f32| {
            let v = c + Vec2::from_angle(angle).rotate(Vec2::new(t.cos() * rx, t.sin() * rz));
            [v.x, h, v.y]
        };
        scuff(k, [x, z], 0.179, 0.52, DARK);
        for j in 0..8 {
            let t = -2.24 + 0.56 * j as f32;
            let h = 0.021 + 0.012 * t.cos();
            k.face(
                &[
                    at(t, 0.009, 0.116, 0.077),
                    at(t + 0.56, 0.009, 0.116, 0.077),
                    at(t + 0.56, h, 0.146, 0.099),
                    at(t, h, 0.146, 0.099),
                ],
                EARTH,
            );
        }
        for i in 0..4 {
            let t = i as f32;
            let p = at(t - 1.6, 0.004, 0.231, 0.121);
            k.dome(p, 0.029 + t * 0.004, 0.032, 5, EARTH);
            k.beam(
                p,
                [p[0] + 0.093, 0.024, p[2] + 0.03 * (t - 2.)],
                0.014,
                0.008,
                [0.31, 0.29, 0.073],
            );
        }
    }
}

// Fracture a low stone along two uneven rings. The exposed face is
// cooler than the dust at its foot, chipped ochre edges catching light.
fn flint(k: &mut Kit, base: P, r: f32, seed: usize, ink: Rgb) {
    let point = |i: usize, j: usize| {
        let i = i % 7;
        let t = TAU * i as f32 / 7. + seed as f32 * 2.4;
        let split = ((i * 13 + seed * 7) % 9) as f32 / 8.;
        let (s, c) = (t + 0.14 * j as f32).sin_cos();
        let [span, h] = [
            [0.91 + 0.14 * split, -0.06],
            [0.72 + 0.21 * split, 0.46 + 0.25 * split],
            [0.38 + 0.26 * split, 0.75 + 0.17 * split],
        ][j];
        [
            base[0] + r * (c * span - 0.168 * h),
            base[1] + r * h,
            base[2] + r * (s * span * 0.85 + 0.108 * h),
        ]
    };
    for i in 0..7 {
        let v = 0.76 + 0.061 * ((i * 7 + seed) % 6) as f32;
        for j in 0..2 {
            let [a, b, c, d] = [point(i, j), point(i, j + 1), point(i + 1, j + 1), point(i + 1, j)];
            let shade = v * (0.61 + 0.34 * j as f32);
            k.face(&[a, b, c], ink.map(|x| x * shade));
            k.face(&[a, c, d], ink.map(|x| x * shade * 0.84));
        }
        let apex = [base[0] - 0.13 * r, base[1] + r, base[2] + 0.07 * r];
        k.face(&[point(i, 2), apex, point(i + 1, 2)], ink.map(|x| x * v * 1.09));
    }
}

fn crater(k: &mut Kit, burned: bool) {
    // Continuous lip instead of isolated wedges. A dark undershot band
    // turns into rolled earth and then into tiny interrupted islands of
    // dirt at the rim. The scar is elongated along the last seen flight.
    const N: usize = 38;
    let center = if burned { CHAR } else { DARK };
    let loam = if burned {
        [0.091, 0.058, 0.039]
    } else {
        [0.127, 0.087, 0.054]
    };
    let ring = |i: usize, j: usize| {
        let i = i % N;
        let t = TAU * i as f32 / N as f32;
        let (s, c) = t.sin_cos();
        let grain = ((i * i * 7 + i * 43 + 23) % 37) as f32 / 36.;
        let lobe = 0.021 * (3. * t - 0.45).sin() + 0.018 * (7. * t).cos();
        let lift = 0.017 + 0.032 * grain + 0.026 * (5. * t).cos().abs();
        let [r, h] = [
            [0.118, 0.006],
            [0.177 + 0.014 * grain, 0.014],
            [0.239 + 0.015 * grain, lift],
            [0.29 + 0.036 * grain, lift * 0.68],
            [0.319 + 0.095 * grain, 0.002],
        ][j];
        [c * (r + lobe), h, s * (r + lobe) * 0.712]
    };
    for i in 0..N {
        let gain = 0.81 + 0.041 * ((i * 3) % 11) as f32;
        k.face(&[ring(i, 0), [0., 0.005, 0.], ring(i + 1, 0)], center);
        for (j, ink) in [center, center.map(|v| v * 1.34), loam, loam.map(|v| v * 1.12)]
            .into_iter()
            .enumerate()
        {
            let [a, b, c, d] = [ring(i, j), ring(i + 1, j), ring(i + 1, j + 1), ring(i, j + 1)];
            k.face(&[a, b, c], ink.map(|x| x * gain));
            k.face(&[a, c, d], ink.map(|x| x * gain * 0.92));
        }
        let (s, c) = (i as f32 * 2.399).sin_cos();
        let u = ((i * 17) % 23) as f32 / 23.;
        let span = 0.309 + u * 0.221;
        let p = [span * c, 0.003, span * s * 0.77];
        let r = 0.012 + 0.041 * (1. - u).powi(2);
        if !i.is_multiple_of(3) {
            flint(k, p, r, i, if i % 4 == 0 { EARTH } else { loam });
        } else {
            k.face(
                &[
                    p,
                    [p[0] - 0.083 * c, 0.016, p[2] - 0.047 * s],
                    [p[0] + s * r, 0.004, p[2] - c * r],
                ],
                DARK,
            );
        }
    }
    if burned {
        k.dome([0.076, 0.008, -0.035], 0.087, 0.084, 12, [0.046, 0.044, 0.041]);
        for (x, z) in [(0.18, -0.12), (-0.2, 0.097), (-0.124, -0.175)] {
            k.beam([x, 0.048, z], [x * 1.83, 0.007, z * 1.36], 0.029, 0.019, CHAR);
        }
    } else {
        for (i, (x, z, r)) in [
            (0.029, 0.018, 0.123),
            (-0.086, -0.064, 0.086),
            (0.157, 0.074, 0.057),
            (-0.113, 0.092, 0.036),
            (0.151, -0.102, 0.035),
        ]
        .into_iter()
        .enumerate()
        {
            flint(k, [x, 0.01, z], r, i, [0.142, 0.124, 0.098]);
        }
    }
}
