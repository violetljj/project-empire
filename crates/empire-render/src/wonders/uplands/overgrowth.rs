//! A roofless gate. Deep wet beds, a broken upper cornice and silver bark.
//! The cedar shoulders the stones on one side; only a stump remains opposite.
use super::*;

const BED: Vec3 = Vec3::new(0.043, 0.053, 0.064);
const BARK: Vec3 = Vec3::new(0.059, 0.032, 0.018);

fn lichen(k: &mut Kit, p: Vec3, length: f32, seed: f32) {
    for i in 0..10 {
        let t = i as f32 / 9.;
        let u = (seed * 17. + 43. * t).cos();
        let q = p + Vec3::new(length * (t - 0.5), 0.029 * u, 0.033 * (t * 21.).sin());
        let s = 0.056 + 0.029 * u;
        k.dome(
            q.to_array(),
            s * 1.49,
            s * 0.866,
            6,
            (MOSS * (0.81 + u * 0.53)).to_array(),
        );
        if i % 3 == 1 {
            for j in 0..4 {
                let h = (i * 7 + j) as f32;
                let a = Vec3::new(0.106 * h.cos(), 0.11 + 0.057 * h.sin(), 0.065 * (h * 13.).cos());
                let r = a.cross(Vec3::Z) * 0.147;
                quad(
                    k,
                    [q, q + a * 0.47 + r, q + a, q + a * 0.47 - r],
                    MOSS * (1.19 + 0.47 * h.sin()),
                );
            }
        }
    }
}

pub(super) fn fracture(k: &mut Kit, dir: f32, tall: bool) {
    let v = |x, y, z| Vec3::new(dir * x, y, z);
    let segments = if tall { 7 } else { 3 };
    let stone = |angle: f32, r: f32, z: f32| v(2.71 - r * angle.cos(), 2.679 + r * angle.sin(), z);
    // One face per aged stratum, not a uniform bent bar. Broken ends
    // expose dark joints and a vein of pale calcite behind the archivolt.
    for i in 0..segments {
        let wave = (i as f32 * 4.32 + dir).cos();
        let a = i as f32 * 0.133;
        let b = a + 0.126;
        let h = if i + 1 == segments { -0.21 } else { 0.074 * wave };
        let c = STONE * (0.833 + 0.27 * wave);
        let r = 2.244 + wave * 0.047;
        let s = 3.107 + h;
        let front = 0.441 + 0.034 * wave;
        let rim = |z| {
            [
                stone(a, r, z),
                stone(a, s, z),
                stone(b, s - 0.032, z),
                stone(b, r + 0.019, z),
            ]
        };
        let (back, face) = (rim(-0.461), rim(front - 0.059));
        if i + 1 < segments {
            let mortar = |angle| {
                [
                    stone(angle, 2.35, -0.371),
                    stone(angle, 2.85, -0.371),
                    stone(angle, 2.85, 0.342),
                    stone(angle, 2.35, 0.342),
                ]
            };
            join(k, mortar(b - 0.021), mortar(b + 0.028), BED * 0.58);
        }
        join(k, back, face, c * 0.59);
        quad(k, back, c * 0.87);
        let bevel = [
            stone(a + 0.008, r + 0.046, front),
            stone(a + 0.008, s - 0.04, front),
            stone(b - 0.008, s - 0.064, front),
            stone(b - 0.008, r + 0.052, front),
        ];
        join(k, face, bevel, c * 1.19);
        quad(k, bevel, c);
        for (inner, outer, gain) in [
            (r + 0.07, r + 0.144, 0.57),
            (r + 0.152, r + 0.181, 1.31),
            (s - 0.147, s - 0.095, 0.67),
        ] {
            let z = front + 0.009;
            quad(
                k,
                [
                    stone(a + 0.006, inner, z),
                    stone(a + 0.006, outer, z),
                    stone(b - 0.006, outer, z),
                    stone(b - 0.006, inner, z),
                ],
                STONE * gain,
            );
        }
        // A branching fault down the face of the wedge.
        let mut old = stone(a + 0.064, s - 0.063, front + 0.011);
        for j in 0..5 {
            let q = j as f32;
            let point = stone(
                a + 0.062 + 0.014 * (wave * 6. + q * 4.3).sin(),
                s - 0.114 - q * 0.082,
                front + 0.013,
            );
            bar(k, old, point, 0.009 + 0.006 * wave, BED * 0.5);
            old = point;
        }
        if i % 2 == 0 {
            lichen(k, stone(b - 0.019, s - 0.049, front - 0.057), 0.225, dir + wave);
        }
        if i + 1 == segments {
            for j in 0..14 {
                let t = j as f32;
                let q = stone(b, r + 0.14 + 0.086 * (j % 4) as f32, 0.345 * (t * 7.).cos());
                let d = v(0.112 + 0.055 * t.sin(), 0.13 + 0.086 * t.cos(), 0.025);
                let across = v(0.121, -0.081, 0.);
                let tip = q + d;
                for side in [-1., 1.] {
                    k.face(
                        &[q - across, tip, q + Vec3::Z * side * 0.146].map(|a| a.to_array()),
                        (STONE * (0.7 + 0.43 * t.sin())).to_array(),
                    );
                    k.face(
                        &[q + across, tip, q + Vec3::Z * side * 0.146].map(|a| a.to_array()),
                        (BED * 1.44).to_array(),
                    );
                }
            }
        }
    }
    lichen(k, v(-0.49, 2.687, 0.45), 0.49, dir * 0.67);
    lichen(k, v(0.36, 0.999, 0.62), 0.61, dir);
}

// Growth rings follow the bend of the root; a bark ribbon runs across
// several joints and the bright inner edge appears where the old limb broke.
fn limb(k: &mut Kit, points: &[(Vec3, f32)], seed: f32) {
    let mut last = [Vec3::ZERO; 12];
    for (i, &(p, r)) in points.iter().enumerate() {
        let tangent =
            (points[(i + 1).min(points.len() - 1)].0 - points[i.saturating_sub(1)].0).normalize_or(Vec3::Y);
        let a = tangent.cross(Vec3::Z).normalize_or(Vec3::X);
        let b = a.cross(tangent);
        let next = std::array::from_fn(|j| {
            let u = j as f32 * TAU / 12.;
            let v = u + seed + i as f32 * 0.146;
            p + (a * v.cos() + b * v.sin()) * r * (1. + 0.142 * (u * 5. + seed).cos())
        });
        if i > 0 {
            for j in 0..12 {
                let m = (j + 1) % 12;
                let c = BARK * (0.91 + 0.58 * (j as f32 * 24. + seed).sin());
                quad(k, [last[j], next[j], next[m], last[m]], c);
                if j % 3 == 0 && r > 0.075 {
                    bar(k, last[j], next[j], r * 0.095, c * 1.6);
                }
            }
        }
        last = next;
    }
    k.face(&last.map(|v| v.to_array()), (BARK * 1.41).to_array());
}

pub(super) fn root(k: &mut Kit, dir: f32, tall: bool) {
    let v = |x, y, z| Vec3::new(dir * x, y, z);
    let shoulder = v(-0.53, 2.45, 0.035);
    limb(
        k,
        &[
            (v(-1.34, -0.7, -0.59), 0.47),
            (v(-1.21, 0.15, -0.32), 0.44),
            (v(-0.91, 1.38, -0.059), 0.37),
            (shoulder, 0.349),
            (v(-0.948, 3.34, -0.062), 0.276),
            (v(-1.314, 3.54, -0.269), 0.173),
            (v(-1.596, 3.95, -0.293), 0.104),
            (v(-1.55, 4.26, -0.31), 0.038),
        ],
        dir,
    );
    for i in 0..6 {
        let t = i as f32;
        let d = 0.44 * (t * 5.).sin();
        let r = 0.19 + 0.05 * (t * 3.).cos();
        limb(
            k,
            &[
                (shoulder, 0.202),
                (v(-0.811 + d * 0.2, 1.85, 0.33 + 0.072 * t), r),
                (v(-0.648 + d, 1.21, 0.56 + 0.056 * t), r * 0.89),
                (v(-0.611 + d * 1.24, 0.69, 0.78 + 0.049 * t), r * 0.72),
                (v(-0.571 + d * 1.84, 0.32, 0.92), r * 0.47),
                (v(-0.455 + d * 2.16, -0.86, 1.02 + 0.07 * t), 0.03),
            ],
            t,
        );
    }
    // The old tree leans out over the rock rather than closing the road.
    if tall {
        let split = v(-1.42, 3.81, -0.21);
        let elbow = v(-1.96, 4.12, -0.12);
        limb(
            k,
            &[
                (v(-1.13, 3.42, -0.25), 0.159),
                (split, 0.133),
                (elbow, 0.112),
                (v(-2.46, 4.14, -0.17), 0.068),
                (v(-2.82, 4.41, -0.11), 0.021),
            ],
            1.09,
        );
        limb(
            k,
            &[
                (elbow, 0.094),
                (v(-2.14, 4.51, -0.28), 0.061),
                (v(-2.006, 4.8, -0.28), 0.012),
            ],
            1.23,
        );
        for i in 0..8 {
            let a = i as f32 * TAU / 8.;
            lichen(
                k,
                elbow + v(a.sin() * 0.427, 0.046 + 0.076 * a.sin(), 0.16 * a.cos()),
                0.29,
                a,
            );
        }
    }
    for i in 0..6 {
        let a = i as f32;
        let pos = v(-0.84 - 0.083 * a, 0.56 - 0.19 * a, 0.74 + 0.075 * a);
        let top = pos + v(0.179, 0.86 + 0.32 * (a * 3.).cos(), -0.102);
        let lo = pos - Vec3::Y * 1.72;
        let cut = |r: f32, t: f32| {
            [
                v(-r, 0., 0.),
                v(0., 0., r * 0.644),
                v(r, 0., 0.),
                v(0., 0., -r * 0.75),
            ]
            .map(|d| lo.lerp(top, t) + d)
        };
        join(k, cut(0.417, 0.), cut(0.236, 0.69), BED * (0.91 + 0.21 * a.cos()));
        join(k, cut(0.236, 0.69), cut(0.187, 0.745), SLATE * 0.372);
        join(k, cut(0.187, 0.745), cut(0.011, 1.), BED * 1.37);
    }
}
