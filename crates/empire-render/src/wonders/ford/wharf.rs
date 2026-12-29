//! The undershot mill and its fisher's landing have lived in cold water
//! for decades. Dark ends below the flood mark; ochre at the dry cuts.
use super::*;

const MOSS: Vec3 = Vec3::new(0.067, 0.084, 0.027);
const WATERLOGGED: Vec3 = Vec3::new(0.027, 0.022, 0.016);

pub(super) fn ties(k: &mut Kit, b: &Span, map: &MapDocument) {
    b.threshold(k, map);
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
        let wet = 0.793 + 0.166 * (i as f32 * 3.9).sin();
        let split = 0.012 * (i as f32 * 6.97).cos();
        // A raked, split board. Green at the edges where water collects;
        // soot-dark at the rib and exposed grain on the sheared end.
        let pt = |u: f32, z: f32, d: f32| {
            // Worn ends are not all square to the blade. Keep the
            // bottom of every blade fixed to its original cog.
            radial * (0.826 + u * (0.234 + (0.37 + 1.44 * z) * split))
                + side * (u * 0.098 + d)
                + Vec3::Z * z
        };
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
                let mut lip = rim(a1);
                lip.reverse();
                quad(k, lip, CUT * (1.17 * wet));
            }
            a0 = a1;
        }
        for end in [-1., 1.] {
            let start = pt(0., end * 0.208, 0.);
            bar(k, start, pt(0.54, end * 0.208, -0.082), 0.052, INK);
            k.inlay(Stock::Brass, |k| {
                spindle(
                    k,
                    start,
                    start + Vec3::Z * end * 0.115,
                    0.043,
                    0.029,
                    OXIDE.lerp(BRASS, 0.105),
                )
            });
        }
    }
    for z in [-0.186, 0.186] {
        spindle(
            k,
            p(0., 0., z - 0.052),
            p(0., 0., z + 0.052),
            0.224,
            0.227,
            INK,
        );
    }
}

// Fragmented, tapering whitewater where the blades enter the stream.
// The flecks never span the width of a wheel or cross a cutwater.
pub(super) fn wash(k: &mut Kit, axis: Vec3) {
    let p = Vec3::new;
    let water = axis.with_y(0.019);
    // Travel is -X. Short cross-stream cusps wrap the entering blades;
    // broken ribbons turn and fan out around the far end of the buckets.
    // No unbroken line can read as a timber projecting from the wheel.
    k.inlay(Stock::Spume, |k| {
        for side in [-1., 1.] {
            let discharge = side < 0.;
            let count = if discharge { 11 } else { 7 };
            for i in 0..count {
                let seed = i as f32 * 2.374 + side;
                let eddy = (3.52 * seed).sin();
                let near = i < 5;
                // On the discharge side the field of bubbles widens,
                // beyond the rotating cheeks and the shadow of the wheel.
                let offset = if near {
                    -0.284 + i as f32 * 0.151
                } else {
                    0.416 * seed.sin() + 0.087
                };
                let fan = 0.48 * (seed * 3.71).sin() + 0.89 * offset;
                let start = if near { 0.635 } else { 0.937 } + 0.139 * (seed * 3.42).cos();
                let span = if near { 0.104 } else { 0.178 } + 0.041 * eddy;
                let size = 0.029 + 0.009 * seed.cos();
                let tone = p(0.282, 0.396, 0.437) * (0.89 + eddy * 0.22);
                k.linen(5, 2, |j, bank| {
                    let u = j as f32 * 0.2;
                    let t = if discharge { u } else { 1. - u };
                    let w = 4. * t * (1. - t);
                    let v = bank as f32 - 1.;
                    // Submerge both banks. An opaque upturned edge looks
                    // like a piece of white card hanging from the bucket.
                    let rise = if near { 0.051 } else { 0.023 };
                    let taper = 0.86 + 0.27 * (seed + 10.27 * u).sin();
                    let crest = (rise + 0.006 * eddy) * w * (1. - 1.24 * v.abs()) * taper;
                    let tongue = t * 2. - 1.;
                    let z = offset
                        + if near {
                            0.116 * tongue
                        } else {
                            0.171 * t * fan
                        };
                    let curl = w * (if near { 0.074 } else { 0.046 }) * (eddy + 0.2);
                    let bend = if near { 0.23 } else { -0.71 * fan };
                    let fray = v * size * (0.09 + w) * taper;
                    let pt = p(
                        side * (start + span * tongue)
                            + if near { curl } else { 0. }
                            + fray * if near { side } else { bend },
                        -0.005 + crest,
                        z + if near { 0. } else { 1.32 * curl } - fray,
                    );
                    (axis.with_y(0.) + pt, tone * (1.09 - 0.38 * t))
                });
            }
        }
    });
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

// The eddy hugs the pile; do not draw a complete ring around a
// selectable site. Both the highlights and their supports yield to ships.
pub(super) fn eddy(k: &mut Kit, centre: Vec3, phase: f32) {
    k.inlay(Stock::Spume, |k| {
        for distance in [0.107, 0.188] {
            k.linen(7, 2, |i, j| {
                let u = i as f32 / 7.;
                let v = j as f32 - 1.;
                let w = 4. * u * (1. - u);
                let (s, c) = (phase + 2.54 - 3.32 * u - 6.23 * distance).sin_cos();
                let r = distance + (0.003 + 0.015 * w) * v + 0.013 * (12.39 * u).sin();
                let ridge = -0.003 + (0.022 - 0.026 * v.abs()) * w;
                let wave = Vec3::new(c * r, ridge, s * r);
                (
                    centre + wave,
                    Vec3::new(0.213, 0.346, 0.376) * (1.51 - distance * 2.5),
                )
            });
        }
    });
}

pub(super) fn landing(k: &mut Kit, x: f32, side: f32) {
    let p = |u, y, z| Vec3::new(x + u, y, side + z);
    for s in [-1., 1.] {
        eddy(k, p(s * 0.859, 0., 0.76), 0.8 * s);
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
        let log = (a * 24.03 - 0.82).sin();
        let timber = CUT * (0.653 + 0.214 * grain);
        let salt = timber.lerp(Vec3::new(0.269, 0.238, 0.189), 0.34 + 0.14 * log);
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
        // A continuous board samples the new timber cut along its length.
        // Remove the three paper-thin beams that impersonated grain.
        let breaks = [0., 0.223, 0.862, 1.];
        for pair in breaks.windows(2) {
            let (a, b) = (plank(pair[0]), plank(pair[1]));
            for j in [0, 2, 3] {
                let n = (j + 1) % 4;
                quad(k, [a[j], b[j], b[n], a[n]], timber * 0.67);
            }
        }
        k.strake(3, i, |j, v| {
            let section = plank(breaks[j]);
            let lift = [0., 0.003, 0.][v];
            let point = section[2].lerp(section[1], v as f32 * 0.5) + Vec3::Y * lift;
            let wear = [0.52, 1.04, 1.03, 0.49][j] * [0.71, 1.11, 0.87][v];
            // Traffic polishes the centre; the outer boards still show
            // grey salt, especially at the water end of the grain.
            let dry = (i as f32 - 6.).abs() / 6.;
            let bleach = (0.46 * dry + 0.51 * breaks[j] + 0.14 * grain).clamp(0., 1.);
            (point, timber.lerp(salt, bleach) * wear)
        });
        let mut toe = plank(1.);
        toe.reverse();
        quad(k, toe, OAK * 0.59);
        // A hand-peened head, flush to the actual bow of the plank.
        // The shank and bottom plate of a turned cylinder were buried.
        for z in [0.121, 0.718] {
            let crown = top - 0.013 * (z / end).powi(2) + 0.003;
            let peg = Vec3::new(a + 0.018 * log, crown, side + z + 0.015 * grain);
            k.inlay(Stock::Steel, |k| {
                let head = peg + Vec3::Y * 0.006;
                let rim = |i: u32| {
                    let (s, c) = (i as f32 * (TAU / 6.) + grain).sin_cos();
                    peg + Vec3::new(0.013 * s, 0.0009, 0.012 * c)
                };
                for j in 0..6 {
                    k.face(&[head, rim(j), rim(j + 1)].map(|p| p.to_array()), (INK * 1.12).to_array());
                }
            });
        }
    }
    // Pay the spare line out in loose flat turns. Its end runs over the
    // last lap and trails down the boards instead of capping a cylinder.
    cord(k, 48, Vec3::Y, 0.015, FLAX * 0.83, |t| {
        let turn = (t * 48. / 42.).min(1.);
        let (s, c) = (3. * TAU * turn).sin_cos();
        let r = 0.071 + 0.135 * turn + 0.006 * (turn * 37.).sin();
        let tail = (8. * t - 7.).max(0.);
        let x = 0.096 + r * s + 0.351 * tail;
        let z = 0.442 + r * c * 0.79 - 0.135 * (tail * 3.91).sin().powi(2);
        let y = 0.288 + 0.005 * (11.1 * x).sin() + 0.029 * (1. - (t * 9. - 8.).abs()).max(0.);
        p(x, y, z)
    });
}

pub(super) fn fishing_tackle(k: &mut Kit) {
    let p = Vec3::new;
    // A waxed canvas creases where the three lashings hold the traps.
    // Its crown sags between hoops, with a rolled edge at either end.
    let cloth = |t: f32, v: f32| {
        let (s, c) = (std::f32::consts::PI * v).sin_cos();
        let fold = 0.013 * (t * 3. * TAU).sin() + 0.006 * (5. * TAU * v + 1.8 * t).sin();
        let end = 0.018 * (1. - 16. * t.min(1. - t)).max(0.);
        let h = 0.221 + fold + end + 0.027 * t;
        p(-0.411 + 0.684 * t, 0.128 + h * s, -(0.207 + fold + end) * c)
    };
    k.linen(21, 12, |i, j| {
        let t = i as f32 / 21.;
        let v = j as f32 / 12.;
        let patch = if (12..=17).contains(&i) && j < 5 {
            0.91
        } else {
            1.
        };
        let tint = if i == 1 || i == 18 {
            OXIDE.lerp(FLAX, 0.25)
        } else {
            OXIDE * 1.11
        };
        let colour = tint * patch * (0.62 + 0.44 * (std::f32::consts::PI * v).sin());
        (cloth(t, v), colour)
    });
    for t in [0.09, 0.433, 0.859] {
        cord(k, 12, Vec3::X, 0.012, FLAX * 0.68, |v| {
            let a = cloth(t, v);
            a + p(0., a.y - 0.128, a.z) * 0.038
        });
    }
    for s in [-1., 1.] {
        bar(
            k,
            p(-0.414, 0.167, 0.227 * s),
            p(0.241, 0.167, 0.227 * s),
            0.042,
            OAK,
        );
        for t in [0.09, 0.433, 0.859] {
            let x = -0.411 + t * 0.684;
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
