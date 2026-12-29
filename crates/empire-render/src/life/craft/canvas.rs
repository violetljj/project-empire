//! Cloth fittings share the street batch's depth and fog. Each colourway of
//! the freestanding stall is one immutable mesh; only its instance tag changes.
use super::{ASH, BRASS, Batch, FLAX, Kit, Mesh, TIMBER, Vec3};
use std::f32::consts::{PI, TAU};

// See life/linen.wesl. Negative UV0.x marks cut cloth and its moving hardware.
// This namespace cannot overlap the merchant or grass animation channels.
#[derive(Clone, Copy)]
pub(super) enum Cut {
    Hanging = 1,
    Span,
    Scallop,
    Shade,
    Back,
    Batten,
    RearBatten,
    Balance,
}

impl Batch {
    pub(super) fn sheet(
        &mut self,
        cols: usize,
        rows: usize,
        cut: Cut,
        weight: f32,
        stitch: impl Fn(usize, usize, f32, f32) -> (Vec3, Vec3),
    ) {
        let mut k = Kit::default();
        k.linen(cols, rows, |i, j| {
            stitch(i, j, i as f32 / cols as f32, j as f32 / rows as f32)
        });
        let start = self.positions.len();
        self.mount(k);
        for j in 0..=rows {
            let v = j as f32 / rows as f32;
            for i in 0..=cols {
                let n = start + j * (cols + 1) + i;
                self.uv[n] = [i as f32 / cols as f32 - 5., v];
                let tension = match cut {
                    Cut::Span => 4. * v * (1. - v),
                    _ => v,
                };
                self.motion[n] = [tension * weight, cut as u8 as f32];
            }
        }
    }

    /// A sprung roof, held at two horizontal rails, and a free scalloped
    /// edge. Both patches start from precisely the same stitched eave.
    pub(super) fn sail(&mut self, dye: Vec3, rail: Vec3, eave: Vec3, width: f32) {
        const BAYS: usize = 7;
        const COLS: usize = 8 * BAYS;
        let linen = Vec3::new(0.94, 0.781, 0.525);
        let band = |i: usize| {
            if i == 0 || i == COLS {
                dye * 0.65
            } else if i.is_multiple_of(8) {
                dye.lerp(linen, 0.29)
            } else if (i / 8).is_multiple_of(2) {
                dye
            } else {
                linen
            }
        };
        let cloth = |u: f32, v: f32| {
            let arch = 4. * v * (1. - v);
            let belly = 4. * u * (1. - u);
            let gather = (u * BAYS as f32 * TAU + 0.72 * arch).cos();
            let pull = 0.039 + 0.011 * belly + 0.008 * gather + 0.006 * (18.6 * u + 3.7 * v).sin();
            rail.lerp(eave, v) + Vec3::new(width * (u - 0.5), -arch * pull - 0.006 * belly, 0.)
        };
        self.sheet(COLS, 9, Cut::Span, 0.4, |i, j, u, v| {
            let crest = (u * BAYS as f32 * TAU + 0.5 * v).cos();
            let welt = match j {
                0 | 9 => 0.72,
                1 | 8 => 1.11,
                _ => 1.,
            };
            (cloth(u, v), band(i) * (welt * (1.05 - 0.09 * crest)))
        });
        self.sheet(COLS, 6, Cut::Scallop, 0.26, |i, j, u, v| {
            let t = PI * BAYS as f32 * u;
            let drop = 0.085 + 0.054 * t.sin().powi(2);
            let p = cloth(u, 1.) + Vec3::new(0., -drop * v, (0.013 + 0.014 * (2. * t).sin()) * v);
            let shade = match j {
                4 => band(i) * 0.45,
                5 => linen,
                6 => dye * 0.72,
                _ => band(i) * 0.82,
            };
            (p, shade)
        });
    }

    /// Hardware is not cloth. Move each whole timber and its bindings as a
    /// single body. In particular its thickness never depends on opening.
    fn batten(&mut self, top: Vec3, span: f32, width: f32, reach: f32, cut: Cut) {
        let mut k = Kit::default();
        let y = top.y - span;
        let z = top.z + reach;
        let x = width * 0.5;
        k.beam(
            [-x - 0.027, y, z],
            [x + 0.027, y, z],
            0.036,
            0.036,
            ASH.to_array(),
        );
        for sign in [-1., 1.] {
            let end = sign * x;
            k.boxed([end, y, z], [0.034, 0.047, 0.044], TIMBER.to_array());
            k.boxed(
                [end + sign * 0.017, y, z],
                [0.01, 0.044, 0.04],
                BRASS.to_array(),
            );
            let tie = end - sign * 0.052;
            for offset in [-0.008, 0.004] {
                k.boxed([tie + offset, y, z], [0.01, 0.042, 0.046], FLAX.to_array());
            }
            k.beam(
                [tie, y, z],
                [tie + sign * 0.012, y - 0.069, z + 0.009],
                0.013,
                0.014,
                ASH.to_array(),
            );
        }
        let start = self.positions.len();
        self.mount(k);
        self.uv[start..].fill([-4.5, 1.]);
        self.motion[start..].fill([0., cut as u8 as f32]);
    }

    // The unrolled sheet is cut on the straight grain. During a change of
    // shift the shader winds the unused length round the upper roller.
    fn blind(&mut self, dye: Vec3, back: bool) {
        let (top, span, width, reach, cloth, bar) = if back {
            (
                Vec3::new(0., 1.034, -0.423),
                0.683,
                1.026,
                -0.018,
                Cut::Back,
                Cut::RearBatten,
            )
        } else {
            (
                Vec3::new(0., 0.951, 0.247),
                0.728,
                1.083,
                0.192,
                Cut::Shade,
                Cut::Batten,
            )
        };
        let canvas = dye.lerp(Vec3::new(0.30, 0.239, 0.148), 0.55);
        let edge = dye * 0.61;
        let piping = FLAX * 0.84;
        let cols = if back { 16 } else { 24 };
        self.sheet(cols, 32, cloth, 0.55, |i, j, u, v| {
            let p = top + Vec3::new((u - 0.5) * width, -span * v, reach * v);
            let edge_distance = i.min(cols - i);
            let paint = if edge_distance == 0 || j == 30 || j == 25 {
                edge
            } else if edge_distance == 1 || j == 27 || j == 28 {
                piping
            } else if edge_distance == 2 || (26..=29).contains(&j) {
                dye
            } else {
                canvas * (0.94 + 0.14 * (u * 6. * PI + v).cos())
            };
            (p, paint)
        });
        self.batten(top, span, width, reach, bar);
    }

    /// All three suspension ends and the entire metal pan share one phase.
    /// Unlike flying cloth the bowl must stay level and opaque.
    pub(super) fn suspend(&mut self, start: usize) {
        let phase = (self.frame.translation.dot(Vec3::new(0.17, 0., 0.23))).rem_euclid(1.);
        for i in start..self.positions.len() {
            let loose = self.motion[i][0] > 0.;
            self.uv[i] = [phase - 5., f32::from(u8::from(loose))];
            self.motion[i] = [0., Cut::Balance as u8 as f32];
        }
    }
}

fn booth(dye: Vec3) -> Batch {
    let mut batch = Batch::default();
    batch.sail(
        dye,
        Vec3::new(0., 1.112, -0.401),
        Vec3::new(0., 1.033, 0.300),
        1.136,
    );
    batch.blind(dye, false);
    batch.blind(dye, true);
    batch
}

pub(crate) fn booth_canopy(dye: [f32; 3]) -> Mesh {
    booth(Vec3::from(dye)).finish()
}

#[test]
fn fixed_rails_share_the_eave_but_only_the_scallops_can_fly() {
    let batch = booth(ASH);
    let mut seam = Vec::new();
    let mut overlap = Vec::new();
    let mut hardware = [0; 2];
    for i in 0..batch.positions.len() {
        let [u, v] = batch.uv[i];
        let [weight, kind] = batch.motion[i];
        let p = Vec3::from(batch.positions[i]);
        assert!((-5.0..=-4.0).contains(&u) && (0.0..=1.0).contains(&v));
        assert!((0.0..1.0).contains(&weight));
        assert!(Vec3::from(batch.normals[i]).is_normalized());
        assert!(p.x.abs() <= 0.57 && p.z.abs() <= 0.5);
        if kind == Cut::Span as u8 as f32 && (v == 0. || v == 1.) {
            assert_eq!(weight, 0.);
            if v == 1. {
                seam.push(p);
            }
        }
        if kind == Cut::Scallop as u8 as f32 && v == 0. {
            assert_eq!(weight, 0.);
            overlap.push(p);
        }
        if kind == Cut::Batten as u8 as f32 || kind == Cut::RearBatten as u8 as f32 {
            assert_eq!([weight, v], [0., 1.]);
            hardware[usize::from(kind == Cut::RearBatten as u8 as f32)] += 1;
        }
    }
    assert!(!seam.is_empty() && hardware.iter().all(|n| *n > 0));
    assert_eq!(seam, overlap);
}

#[test]
fn pan_does_not_drift_away_from_its_three_cords() {
    let mut b = Batch::default();
    b.weigh_pan();
    let mut fixed = 0;
    for (&[u, v], &m) in b.uv.iter().zip(&b.motion) {
        assert_eq!(m, [0., Cut::Balance as u8 as f32]);
        assert_eq!(u, b.uv[0][0]);
        if v == 0. {
            fixed += 1;
        } else {
            assert_eq!(v, 1.);
        }
    }
    assert_eq!(fixed, 6);
}
