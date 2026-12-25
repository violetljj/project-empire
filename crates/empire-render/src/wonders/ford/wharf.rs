//! The undershot mill and its fisher's landing have lived in cold water
//! for decades. Dark ends below the flood mark; ochre at the dry cuts.
use super::*;

const MOSS: Vec3 = Vec3::new(0.067, 0.084, 0.027);
const WATERLOGGED: Vec3 = Vec3::new(0.027, 0.022, 0.016);

pub(super) fn ties(k: &mut Kit, b: &Span, map: &MapDocument) {
    let p = Vec3::new;
    for s in [-1., 1.] {
        let x = s * (b.radius - 1.32);
        let y = b.y(map, x);
        for v in [-1., 1.] {
            // The fender leans back onto the side, not a competing pillar.
            let head = p(x, y + 0.049, (b.half + 0.016) * v);
            let toe = p(x, -0.27, (b.half + 0.244) * v);
            let tide = toe.lerp(head, 0.57);
            spindle(k, toe, tide, 0.142, 0.115, WATERLOGGED);
            spindle(k, tide, head, 0.115, 0.104, OAK);
            spindle(k, head, head + Vec3::Y * 0.045, 0.106, 0.092, CUT);
            twist(
                k,
                toe.lerp(head, 0.715),
                toe.lerp(head, 0.912),
                0.109,
                FLAX * 0.52,
            );
            for i in 0..4 {
                let z = (b.half + 0.049) * v;
                let u = x + s * (0.225 + 0.113 * i as f32);
                let start = p(u, b.y(map, u) * 0.71, z);
                let end = start - p(0.147 * s, 0.263 + 0.146 * (i as f32 * 7.).cos(), 0.);
                bar(k, start, end, 0.029, MOSS * 0.75);
                for j in 0..6 {
                    let h = j as f32;
                    let q = start.lerp(end, h * 0.19);
                    let r = p(0.043 * (11. * h).sin(), 0., 0.043 * v);
                    quad(
                        k,
                        [
                            q,
                            q + r - Vec3::Y * 0.054,
                            q - Vec3::Y * 0.094,
                            q - r - Vec3::Y * 0.049,
                        ],
                        MOSS * (0.79 + 0.32 * (h + u).cos()),
                    );
                }
            }
        }
    }
}

pub(super) fn paddles(k: &mut Kit) {
    let p = Vec3::new;
    for i in 0..20 {
        let a = i as f32 * TAU / 20.;
        let radial = p(a.cos(), a.sin(), 0.);
        let side = p(-a.sin(), a.cos(), 0.);
        let wet = 0.682 + 0.183 * (i as f32 * 3.9).sin();
        // A raked, split board. Green at the edges where water collects;
        // soot-dark at the rib and exposed grain on the sheared end.
        let pt = |u: f32, z: f32, d: f32| radial * (0.826 + u * 0.234) + side * (u * 0.098 + d) + Vec3::Z * z;
        let mut a0 = 0.;
        for (a1, c) in [
            (0.21, WATERLOGGED),
            (0.86, OAK),
            (0.95, OXIDE * 0.52),
            (1., CUT * 0.76),
        ] {
            let rim = |u| {
                [
                    pt(u, -0.314, -0.02),
                    pt(u, 0.314, -0.02),
                    pt(u, 0.314, 0.02),
                    pt(u, -0.314, 0.02),
                ]
            };
            join(k, rim(a0), rim(a1), c * wet);
            if a1 == 1. {
                quad(k, rim(a1), CUT * wet);
            }
            a0 = a1;
        }
        for end in [-1., 1.] {
            let start = pt(0., end * 0.208, 0.);
            bar(k, start, pt(0.54, end * 0.208, -0.082), 0.052, INK);
            spindle(k, start, start + Vec3::Z * end * 0.115, 0.043, 0.029, OXIDE);
        }
    }
    for z in [-0.186, 0.186] {
        spindle(k, p(0., 0., z - 0.052), p(0., 0., z + 0.052), 0.224, 0.227, INK);
    }
}

// Fragmented, tapering whitewater where the blades enter the stream.
// The flecks never span the width of a wheel or cross a cutwater.
pub(super) fn wash(k: &mut Kit, axis: Vec3) {
    let p = Vec3::new;
    let water = axis.with_y(0.019);
    for side in [-1., 1.] {
        for i in 0..18 {
            let u = i as f32;
            let dx = 0.482 + 0.137 * (u * 8.21).sin();
            let start = water + p(dx * side, 0.005 * (u * 2.79).cos(), 0.358 * (u * 7.41).cos());
            let bow = p(0.117 * side, 0.024, 0.063 * u.sin());
            let tip = start + bow * 1.87 - Vec3::Y * 0.048;
            let c = Vec3::new(0.338, 0.48, 0.464) * (0.85 + 0.32 * (u * 13.).cos());
            quad(
                k,
                [
                    start,
                    start + bow + Vec3::Z * 0.019,
                    tip,
                    start + bow - Vec3::Z * 0.021,
                ],
                c,
            );
        }
    }
    // The axle bears on a stout timber truss, not on open water.
    for s in [-1., 1.] {
        let q = water + p(0.409 * s, 0., -0.438);
        bar(
            k,
            q - Vec3::Y * 0.619,
            axis + p(0., 0., -0.428),
            0.154,
            WATERLOGGED,
        );
        bar(
            k,
            axis + p(0.34 * s, 0.34, -0.395),
            axis + p(0.34 * s, 0.04, -0.395),
            0.14,
            OAK,
        );
    }
    bar(
        k,
        axis + p(-0.47, 0.022, -0.406),
        axis + p(0.47, 0.022, -0.406),
        0.191,
        CUT * 0.75,
    );
}

pub(super) fn landing(k: &mut Kit, x: f32, side: f32) {
    let p = |u, y, z| Vec3::new(x + u, y, side + z);
    for s in [-1., 1.] {
        bar(
            k,
            p(s * 0.861, -0.079, 0.71),
            p(s * 0.861, 0.169, 0.061),
            0.117,
            WATERLOGGED,
        );
        bar(
            k,
            p(-0.973, 0.177, 0.424 + s * 0.294),
            p(0.974, 0.177, 0.424 + s * 0.294),
            0.096,
            OAK,
        );
        bar(
            k,
            p(s * 0.821, -0.069, 0.788),
            p(s * 0.327, 0.197, 0.788),
            0.087,
            OXIDE * 0.45,
        );
    }
    for i in 0..13 {
        let a = x + (i as f32 - 6.) * 0.147;
        let end = 0.843 + 0.067 * (i as f32 * 8.4).sin();
        let grain = (a * 16.53).sin();
        let timber = CUT * (0.62 + 0.198 * grain);
        let r = 0.069 + 0.0016 * grain;
        let top = 0.274 + grain * 0.009;
        let plank = |t: f32| {
            let z = side + t * end;
            let y = top - t * t * 0.013;
            [
                Vec3::new(a - r, y - 0.057, z),
                Vec3::new(a - r, y, z),
                Vec3::new(a + r, y, z),
                Vec3::new(a + r, y - 0.057, z),
            ]
        };
        join(k, plank(0.), plank(0.223), timber * 0.49);
        join(k, plank(0.223), plank(0.862), timber);
        join(k, plank(0.862), plank(1.), timber * 0.68);
        quad(k, plank(1.), OAK * 0.59);
        for j in 0..3 {
            let f = j as f32;
            let z = 0.1 * f + 0.145 * (grain + 1.4);
            let u = Vec3::new(a + 0.038 * (f - 1.), top - 0.001, side + z);
            bar(k, u, u + Vec3::new(0.006 * grain, -0.006, 0.287), 0.0064, OAK);
        }
        for z in [0.121, 0.718] {
            let peg = Vec3::new(a, top - 0.024, side + z);
            spindle(k, peg, peg + Vec3::Y * 0.024, 0.012, 0.014, INK);
        }
    }
    for n in 0..3 {
        let loop_at = |i: f32| {
            let a = i / 14. * TAU;
            p(
                0.198 + 0.156 * a.sin(),
                0.286 + 0.026 * n as f32,
                0.382 + 0.146 * a.cos(),
            )
        };
        for i in 0..14 {
            bar(k, loop_at(i as f32), loop_at(i as f32 + 1.), 0.024, FLAX * 0.665);
        }
    }
}

pub(super) fn fishing_tackle(k: &mut Kit) {
    let p = Vec3::new;
    // Fish traps piled under a patched blue-grey canvas. The hoop supports
    // and flax ties break the hull's open, perfectly thin outline.
    for i in 0..6 {
        let x = -0.411 + i as f32 * 0.114;
        let hoop = |j: f32| {
            let a = j * TAU / 20.;
            p(x, 0.131 + 0.249 * a.sin(), 0.207 * a.cos())
        };
        for j in 0..10 {
            let a = hoop(j as f32);
            let b = hoop(j as f32 + 1.);
            let edge = p(0.114, 0., 0.);
            let c = if i == 2 || i == 5 {
                FLAX * 0.62
            } else {
                OXIDE * (0.93 + 0.17 * (j as f32 * 6.86).sin())
            };
            quad(k, [a, b, b + edge, a + edge], c);
            if i % 2 == 0 {
                bar(k, a, b, 0.013, CUT);
            }
        }
    }
    for s in [-1., 1.] {
        bar(
            k,
            p(-0.414, 0.167, 0.227 * s),
            p(0.241, 0.167, 0.227 * s),
            0.042,
            OAK,
        );
        for j in 0..5 {
            let x = -0.361 + j as f32 * 0.126;
            bar(
                k,
                p(x, 0.132, 0.202 * s),
                p(x + 0.02, 0.073, 0.288 * s),
                0.019,
                FLAX * 0.5,
            );
        }
    }
}
