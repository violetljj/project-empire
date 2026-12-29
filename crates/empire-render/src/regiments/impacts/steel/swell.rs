//! A hull slips through the sheet in its death take. Water breaks against
//! the two sides first, then closes over the deck. Only the last public
//! outline is retained; the foam never samples a hidden ship.
use super::super::{Dust, deck_height, dust::Grain, water_surface};
use super::{Filings, Frame};
use bevy::prelude::*;

const LIFT: f32 = 0.014;
const LIFE: f32 = 2.16;
const BREAK: f32 = 1.72;
const RETURN: f32 = 1.28;
const DECK: f32 = 0.61;

#[derive(Default)]
pub(in crate::regiments::impacts) struct Breakers(Vec<Loss>);

struct Loss {
    at: Vec3,
    beam: Vec3,
    keel: Vec3,
    born: f32,
    seed: f32,
}

fn sheet(frame: &Frame, p: Vec2) -> Option<f32> {
    let map = &frame.field.document;
    if !frame.visible(p) {
        return None;
    }
    water_surface(map, p.x, p.y).filter(|_| deck_height(map, p.x, p.y).is_none())
}

fn timer(t: f32, life: f32) -> f32 {
    let u = (t / life).clamp(0., 1.);
    (u * 7.).min(1.) * (1. - u * u).powi(2)
}

impl Breakers {
    pub(in crate::regiments::impacts) fn clear(&mut self) {
        self.0.clear();
    }

    pub(in crate::regiments::impacts) fn founder(
        &mut self,
        frame: &Frame,
        hull: &crate::vat::Hull,
        deck: Transform,
    ) -> bool {
        let (p, x, z) = hull.footprint(deck);
        let Some(y) = sheet(frame, p) else {
            return false;
        };
        let at = Vec3::new(p.x, y + LIFT, p.y);
        if self.0.len() >= 12
            || !frame.in_shot(at, 2.5)
            || x.length_squared() < 0.001
            || z.length_squared() < 0.001
        {
            return false;
        }
        self.0.push(Loss {
            at,
            beam: Vec3::new(x.x, 0., x.y),
            keel: Vec3::new(z.x, 0., z.y),
            born: frame.now,
            seed: p.x * 2.94 + p.y * 0.831,
        });
        true
    }

    pub(in crate::regiments::impacts) fn draw(
        &mut self,
        frame: &Frame,
        dust: &mut Vec<Dust>,
        foam: &mut Filings,
    ) {
        if frame.reduced {
            self.clear();
            return;
        }
        self.0.retain(|m| {
            frame.now - m.born < LIFE && frame.visible(m.at.xz()) && frame.in_shot(m.at, 2.5)
        });
        for m in &self.0 {
            let t = (frame.now - m.born).max(0.);
            // Do not draw an expanding circle like a selection ring.
            for sign in [-1., 1.] {
                m.crest(frame, foam, sign, t, false);
                m.crest(frame, foam, sign, t - DECK, true);
            }
            m.spindrift(frame, dust, foam, t);
        }
    }
}

impl Loss {
    fn wet(&self, frame: &Frame, p: Vec3) -> bool {
        sheet(frame, p.xz()).is_some_and(|y| (y + LIFT - self.at.y).abs() < 0.002)
    }

    fn crest(&self, frame: &Frame, foam: &mut Filings, sign: f32, t: f32, returning: bool) {
        let life = if returning { RETURN } else { BREAK };
        if t <= 0. || t >= life + 0.25 {
            return;
        }
        let side = self.beam.normalize() * sign;
        let keel = self.keel.normalize();
        let half = self.beam.length();
        let length = self.keel.length()
            + if returning {
                0.02
            } else {
                0.28 * (1. - (-1.4 * t).exp())
            };
        // Use a fixed sampling density throughout camera travel. A jagged
        // strip with synchronized peaks reads as white teeth on a hull.
        let n = (self.keel.length() * 46.).clamp(50., 84.) as usize;
        let mut last: Option<([Vec3; 3], Vec4)> = None;
        for j in 0..=n {
            let s = 2. * j as f32 / n as f32 - 1.;
            let end = (1. - s * s).max(0.).sqrt();
            let a = self.seed + s * 8.1 + sign * 2.56;
            let eddy = (a * 0.74 + t * 2.17).cos();
            // The stern settles before the prow. Do not close both
            // ridges at once or draw mirror images on port and starboard.
            let age = (t - 0.094 * (1. + s) - 0.029 * (1. + eddy)).max(0.);
            let power = timer(age, life);
            let coast = 1. - (-1.52 * age).exp();
            let spread = if returning {
                half * (1. - coast * (0.94 + 0.21 * eddy))
            } else {
                half * 0.86 + coast * (0.76 + 0.09 * eddy)
            };
            let rill = (a * 2.68 - t * 3.25).cos();
            let face =
                (0.46 + 0.49 * eddy + 0.24 * rill + 0.16 * (a * 5.34 + t).sin()).clamp(0., 1.);
            let width = (0.044 + face * 0.056 + coast * 0.042) * end;
            let centre = self.at
                + keel * (length * s)
                + side * ((spread + 0.036 * rill) * (0.26 + 0.74 * end));
            let row = [
                centre - side * width,
                centre + Vec3::Y * 0.006,
                centre + side * (width * 0.64),
            ];
            if !row.iter().all(|p| self.wet(frame, *p)) {
                last = None;
                continue;
            }
            let colour = Vec4::new(0.68, 0.87, 0.95, 0.56 * power * end * face);
            if let Some((prev, prior)) = last {
                for i in [0, 2] {
                    foam.positions
                        .extend([prev[i], prev[1], row[i], row[1]].map(|p| p.to_array()));
                    foam.colours.extend(
                        [prior.with_w(0.), prior, colour.with_w(0.), colour].map(|v| v.to_array()),
                    );
                }
            }
            last = Some((row, colour));
        }
    }

    fn spindrift(&self, frame: &Frame, dust: &mut Vec<Dust>, foam: &mut Filings, t: f32) {
        for i in 0..12 {
            let sign = if i % 2 == 0 { 1. } else { -1. };
            let (a, b) = (self.seed + i as f32 * 2.39996).sin_cos();
            let side = self.beam.normalize() * sign;
            let age = t - 0.079 * (i / 2) as f32 - 0.064 * (1. + b);
            if age < 0. {
                continue;
            }
            let base = self.at
                + self.keel * (0.82 * a)
                + side * (self.beam.length() * (1. - 0.3 * a * a) + 0.29 * age);
            if !self.wet(frame, base) {
                continue;
            }
            let power = timer(age, 0.79);
            if power > 0.01 {
                dust.push(Dust {
                    at: base + Vec3::Y * (age * (1.38 + 0.47 * b - 1.62 * age)).max(0.),
                    width: 0.25 + 0.66 * age,
                    height: 0.18 + 0.5 * age,
                    grain: Grain::Water,
                    opacity: 0.52 * power,
                });
            }
            if i % 3 == 0 || frame.span > 18. {
                continue;
            }
            let bob = 0.012 * (age * 8. + i as f32).sin();
            let position =
                base + Vec3::Y * (0.012 + bob + (age * (1.5 + 0.55 * a - 5.8 * age)).max(0.));
            let yaw = self.seed + i as f32 * 1.92 + b * (1. - (-3.2 * age).exp()) * 3.1;
            let edge = (Quat::from_rotation_y(yaw) * side) * (0.066 + 0.042 * b);
            if self.wet(frame, position - edge) && self.wet(frame, position + edge) {
                let fade = 0.9 * timer(age, LIFE - 0.51);
                foam.ribbon(
                    frame,
                    position - edge,
                    position + edge,
                    Vec2::new(0.017, 0.012),
                    Vec4::new(0.064, 0.026, 0.012, fade),
                    Vec4::new(0.34, 0.17, 0.073, fade),
                );
            }
        }
    }
}

#[test]
fn water_meets_the_deck_only_after_the_first_break_and_then_clears() {
    assert_eq!(timer(-0.1, RETURN), 0.);
    assert!(timer(0.3, BREAK) > 0.92);
    assert!(timer(1.16 - DECK, RETURN) > timer(1.16, BREAK));
    assert_eq!(timer(LIFE - DECK - 0.25, RETURN), 0.);
    assert_eq!(timer(LIFE - 0.25, BREAK), 0.);
}
