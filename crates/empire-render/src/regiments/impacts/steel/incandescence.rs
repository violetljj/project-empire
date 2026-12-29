//! Light leaves the small end of the bore. Carry a hot filament and two
//! independent cooler edges on the existing, depth-tested metal stream.
//! A single opaque taper reads as a piece of paper, even at play height.
use super::{Filings, Frame};
use bevy::prelude::*;

#[derive(Clone, Copy)]
struct Seam {
    at: Vec3,
    edge: Vec3,
    dye: Vec4,
}

impl Filings {
    fn fringe(&mut self, frame: &Frame, strip: &[Seam]) {
        let clear = |a: &Seam| frame.visible(a.at.xz()) && frame.visible((a.at + a.edge).xz());
        let mut last = clear(&strip[0]);
        for ab in strip.windows(2) {
            let (a, b) = (ab[0], ab[1]);
            let ok = clear(&b);
            if ok && last {
                self.positions
                    .extend([a.at, a.at + a.edge, b.at, b.at + b.edge].map(|p| p.to_array()));
                self.colours.extend(
                    [a.dye, a.dye.with_w(0.), b.dye, b.dye.with_w(0.)].map(|c| c.to_array()),
                );
            }
            last = ok;
        }
    }

    pub(in crate::regiments) fn siphon(&mut self, frame: &Frame, from: Vec3, to: Vec3, beat: f32) {
        let Some(side) = (to - from).cross(frame.eye).try_normalize() else {
            return;
        };
        // Subdivide the *observed* jet, not the distance to a target.
        // At the mouth a pressure jet is narrow even in a strong crosswind.
        let scale = (from.distance(to) * 0.81).clamp(0.19, 1.);
        let reduced = frame.reduced;
        let power = if reduced { 0.67 } else { 1. };
        let curl = if reduced { 0. } else { scale };
        let rows = std::array::from_fn::<_, 13, _>(|i| {
            let u = i as f32 / 12.;
            let core = (1. - u.powi(6)) * (0.46 + u.min(0.54));
            let (s, c) = (beat - 11.35 * u).sin_cos();
            let lift = (0.083 + 0.032 * c) * core * (2. * u);
            let at = from.lerp(to, u) + (Vec3::Y * lift + side * (s * core * 0.029 * u)) * curl;
            let radius = (0.022 + 0.205 * core * u) * scale;
            let flicker = (beat * 1.36 - u * 20.).sin() * curl;
            (at, radius, core, s * curl, flicker)
        });
        for outside in [true, false] {
            for sign in [-1., 1.] {
                let strip = rows.map(|(at, radius, core, wave, noise)| {
                    let width = 1.0 + wave * sign * 0.25 + noise * 0.211;
                    let (span, dye) = if outside {
                        (width * 1.32, Vec4::new(1.31, 0.224, 0.002, 0.97 * core))
                    } else {
                        (
                            width * 0.53,
                            Vec4::new(2.07, 0.93 + 0.24 * core, 0.058, 0.98 * core.sqrt()),
                        )
                    };
                    Seam {
                        at,
                        edge: side * (radius * sign * span),
                        dye: dye.with_w(dye.w * power),
                    }
                });
                self.fringe(frame, &strip);
            }
        }
        if !reduced {
            for (index, sign) in [(2, -1.), (5, 1.), (8, -1.)] {
                let (p, r, _, s, a) = rows[index];
                let q = rows[index + 3].0;
                let drift = side * (sign * r * (0.67 + 0.43 * s)) + Vec3::Y * (0.065 * scale);
                let hot = Vec4::new(1.61, 0.43, 0.003, 0.65 + 0.24 * a);
                self.glint(
                    frame,
                    p + drift * 0.42,
                    q + drift,
                    r * 0.24,
                    hot.with_w(0.),
                    hot,
                );
            }
        }
    }

    /// Force spreads along the timber before the hot gas rises. No
    /// persistent fire state: this is a single wet flare at contact.
    pub(in crate::regiments::impacts) fn scorch(
        &mut self,
        frame: &Frame,
        at: Vec3,
        out: Vec3,
        t: f32,
        phase: f32,
    ) {
        let side = out.cross(Vec3::Y);
        for i in [-1_f32, 0., 1.] {
            let delay = 0.053 * i.abs();
            let age = (t - delay) / (0.405 - delay);
            if !(0.0..1.).contains(&age) {
                continue;
            }
            let scale = (0.43 + 0.57 * (age * 8.).min(1.)) * (1. - age.powi(3));
            let root = at + side * (i * (0.056 + 0.13 * age)) + out * (0.023 + age * 0.12);
            let height = scale * (0.48 - 0.137 * i.abs()) + 0.17 * age;
            let rows = std::array::from_fn::<_, 6, _>(|j| {
                let v = j as f32 / 5.;
                let curl = (phase + i * 3.1 + age * 12. - v * 6.5).sin();
                let drift = side * (i * 0.12 + 0.077 * curl) + out * (0.156 - 0.192 * v);
                let p = root + Vec3::Y * (height * v + 0.13 * age.powi(2)) + drift * (v * scale);
                let r = (0.113 + 0.048 * curl) * (1. - v * v) * scale;
                (p, r, v)
            });
            for inner in [false, true] {
                for sign in [-1., 1.] {
                    let strip = rows.map(|(at, r, v)| {
                        let power = (1. - age * age) * (1. - v);
                        let (dye, width) = if inner {
                            (
                                Vec4::new(1.93, 0.55 + 0.46 * power, 0.022, 0.97 * power),
                                0.64,
                            )
                        } else {
                            (Vec4::new(1.45, 0.183, 0.005, 0.92 * power.sqrt()), 1.68)
                        };
                        Seam {
                            at,
                            edge: frame.right * (r * width * sign),
                            dye,
                        }
                    });
                    self.fringe(frame, &strip);
                }
            }
        }
    }

    pub(in crate::regiments::impacts) fn discharge(
        &mut self,
        frame: &Frame,
        muzzle: Vec3,
        jet: Vec3,
        scale: f32,
        power: f32,
    ) {
        let Some(side) = jet.cross(frame.eye).try_normalize() else {
            return;
        };
        let hot = Vec4::new(5.4, 3.4, 1.43, power);
        let gold = Vec4::new(3.45, 1.23, 0.1, power * 0.94);
        let ember = Vec4::new(2.75, 0.26, 0.009, 0.);
        for sign in [-1., 1.] {
            let rim = side * (scale * sign);
            let band = [
                (0., 0.039, hot),
                (0.21, 0.135, gold),
                (0.43, 0.191, gold),
                (0.68, 0.113, Vec4::new(2.89, 0.58, 0.036, power * 0.56)),
                (1., 0.048, ember),
            ];
            self.fringe(
                frame,
                &band.map(|(t, w, dye)| Seam {
                    at: muzzle + jet * t,
                    edge: rim * w,
                    dye,
                }),
            );
            self.glint(
                frame,
                muzzle,
                muzzle + jet * (0.60 + 0.18 * sign) + rim * 0.13,
                0.032 * scale,
                gold,
                gold.with_w(0.51 * power),
            );
        }
        self.glint(frame, muzzle, muzzle + jet * 0.68, 0.05 * scale, hot, hot);
    }
}
