//! The road cuts through a diptych. Dawn and the waxing moon over
//! the same ridge recall the two instruments at the river crossing.
//! Relief sits on the slate, below the springer, not on a floating sign.
use super::{BED, BRASS, COPPER, Kit, OXIDE, STONE, Stock, TAU, quad};
use bevy::prelude::*;

const FACE: f32 = 0.448;

pub(super) fn cast(k: &mut Kit, tall: bool) {
    let centre = Vec3::new(0., 1.937, FACE);
    foothills(k, tall);
    k.inlay(Stock::Brass, |k| {
        rim(k, centre, tall);
        if tall {
            rays(k, centre);
        } else {
            moon(k, centre);
        }
    });
}

// A chipped lip is brighter along the upper edge. The lower gate has
// lost a length of the casting, exposing the darker backing slate.
fn rim(k: &mut Kit, centre: Vec3, tall: bool) {
    let rib = |i: i32| {
        let (s, c) = (TAU * (i % 32) as f32 / 32.).sin_cos();
        let axis = Vec3::new(c, s, 0.);
        [
            (0.273, -0.006),
            (0.257, 0.038),
            (0.238, 0.045),
            (0.219, -0.002),
        ]
        .map(|(r, h)| centre + axis * r + Vec3::Z * h)
    };
    for i in 0..32 {
        let (a, b) = (rib(i), rib(i + 1));
        if !tall && (19..=22).contains(&i) {
            if i == 19 {
                k.face(&a.map(|p| p.to_array()), COPPER.to_array());
            } else if i == 22 {
                k.face(&b.map(|p| p.to_array()), BED.to_array());
            }
            continue;
        }
        let polish = 0.87 + 0.21 * (i as f32 * 3.65).sin();
        for (j, dye) in [OXIDE * 0.65, BRASS * polish, COPPER * 0.60]
            .into_iter()
            .enumerate()
        {
            quad(k, [a[j], b[j], b[j + 1], a[j + 1]], dye);
        }
        if i % 4 == 2 {
            let d = (a[0] - centre).truncate().extend(0.).normalize();
            let side = Vec3::Z.cross(d) * 0.032;
            let foot = centre + d * 0.26;
            let tip = centre + d * 0.319;
            let crest = foot + Vec3::Z * 0.033;
            for (p, q, c) in [(foot - side, tip, COPPER), (tip, foot + side, OXIDE)] {
                k.face(&[p, q, crest].map(|v| v.to_array()), c.to_array());
            }
        }
    }
}

fn rays(k: &mut Kit, centre: Vec3) {
    for i in 0..16 {
        let (s, c) = (TAU * i as f32 / 16.).sin_cos();
        let axis = Vec3::new(c, s, 0.);
        let base = centre + axis * 0.064;
        let tip = centre + axis * if i % 2 == 0 { 0.224 } else { 0.155 };
        let side = Vec3::Z.cross(axis) * 0.019;
        let fold = base + axis * 0.037 + Vec3::Z * 0.042;
        for (a, b, ink) in [(base - side, tip, BRASS), (tip, base + side, COPPER)] {
            k.face(&[a, b, fold].map(|v| v.to_array()), ink.to_array());
        }
    }
    k.cabochon(
        centre + Vec3::Z * 0.009,
        Vec3::new(0.096, 0.096, 0.049),
        OXIDE * 0.68,
    );
    k.cabochon(
        centre + Vec3::Z * 0.047,
        Vec3::new(0.069, 0.069, 0.039),
        BRASS,
    );
}

fn moon(k: &mut Kit, centre: Vec3) {
    // A raised edge along the convex side, tapering into two fine horns.
    let section = |i: i32| {
        let t = i as f32 / 22.;
        let (s, c) = (0.967 + 4.31 * t).sin_cos();
        let axis = Vec3::new(c, s, 0.);
        let w = 0.005 + (t * TAU * 0.5).sin() * 0.093;
        let lift = 0.031 + w * 0.42;
        let mid = centre + Vec3::new(0.019, -0.013, 0.);
        [
            (0.186, -0.003),
            (0.173, lift * 0.71),
            (0.171 - w * 0.4, lift),
            (0.163 - w, -0.002),
        ]
        .map(|(r, h)| mid + axis * r + Vec3::Z * h)
    };
    for i in 0..22 {
        let (a, b) = (section(i), section(i + 1));
        for (j, ink) in [COPPER, Vec3::new(0.61, 0.548, 0.379), OXIDE]
            .into_iter()
            .enumerate()
        {
            quad(k, [a[j], b[j], b[j + 1], a[j + 1]], ink);
        }
    }
    let p = centre + Vec3::new(0.059, 0.036, -0.001);
    for v in [Vec3::X, Vec3::Y, Vec3::NEG_X, Vec3::NEG_Y] {
        let edge = p + v * (0.076 + 0.027 * v.y.abs());
        let mid = p + Vec3::Z * 0.045;
        let side = v + Vec3::Z.cross(v);
        quad(
            k,
            [
                mid,
                edge,
                p + side * 0.023,
                p + Vec3::Z.cross(v) * (0.076 + 0.027 * v.x.abs()),
            ],
            BRASS,
        );
    }
}

// Two receding ridges, flaked edges in the light. The lowest band is
// a broken green bed, not a second medallion or a capture marker.
fn foothills(k: &mut Kit, tall: bool) {
    let sign = if tall { 1. } else { -1. };
    for (row, profile) in [
        [0.09, 0.17, 0.125, 0.317, 0.207, 0.151, 0.213, 0.085, 0.052],
        [0.143, 0.087, 0.041, 0.129, 0.113, 0.19, 0.221, 0.142, 0.116],
    ]
    .iter()
    .enumerate()
    {
        let depth = 0.019 + row as f32 * 0.026;
        let up = if row == 0 { 1.323 } else { 1.261 };
        let dye = if row == 0 { STONE * 0.84 } else { BED * 1.23 };
        let cut = |i: usize| {
            let x = (i as f32 - 4.) * 0.086 * sign;
            let z = FACE + depth;
            let y = up + profile[i];
            [
                Vec3::new(x, y + 0.007, FACE - 0.002),
                Vec3::new(x, y - 0.012, z),
                Vec3::new(x, 1.25, z - 0.004),
            ]
        };
        for i in 0..8 {
            let (mut a, mut b) = (cut(i), cut(i + 1));
            if tall {
                std::mem::swap(&mut a, &mut b);
            }
            let value = if a[0].y > b[0].y { 1.08 } else { 0.79 };
            let lip = if row == 0 { STONE * 1.37 } else { OXIDE };
            for (j, c) in [lip, dye * value].into_iter().enumerate() {
                let band = [a[j], b[j], b[j + 1], a[j + 1]];
                k.hewn(&band.map(|v| v.to_array()), c.to_array());
            }
        }
    }
}
