//! An impact on a ship is neither a sword spark nor a land dust ring.
//! Only a public last step, a fresh wound and a loaded hull can start it.
use super::{Dust, Filings, Frame, WorldView, dust::Grain};
use bevy::prelude::*;
use empire_client_core::landings::{Arrival, Landings};
use empire_contracts::generated::ProjectileRenderStateKind as Kind;

pub(super) fn arrivals(prev: &WorldView, frame: &Frame) -> Option<Landings> {
    if frame.reduced || prev.projectiles.is_empty() {
        return None;
    }
    Some(Landings::observed(prev, frame.view, |kind| {
        matches!(kind, Kind::Boulder | Kind::Cannonball | Kind::FireStream)
    }))
}

#[derive(Default)]
pub(super) struct Wakes(Vec<Wake>);

struct Wake {
    at: Vec3,
    out: Vec3,
    born: f32,
    fire: bool,
}

impl Wakes {
    pub(super) fn clear(&mut self) {
        self.0.clear();
    }

    pub(super) fn strike(&mut self, frame: &Frame, at: Vec3, shot: Arrival) {
        let fire = shot.kind == Kind::FireStream;
        if self.0.len() >= 16
            || !frame.visible(at.xz())
            || !frame.in_shot(at, 1.6)
            || self.0.iter().any(|p| {
                p.fire == fire && frame.now - p.born < 0.14 && p.at.distance_squared(at) < 0.12
            })
        {
            return;
        }
        let Some(out) = (-shot.travel).try_normalize() else {
            return;
        };
        self.0.push(Wake {
            at,
            out: Vec3::new(out.x, 0., out.y),
            born: frame.now,
            fire,
        });
    }

    pub(super) fn draw(&mut self, frame: &Frame, dust: &mut Vec<Dust>, filings: &mut Filings) {
        if frame.reduced {
            self.clear();
            return;
        }
        self.0.retain(|w| {
            frame.now - w.born < 0.62 && frame.visible(w.at.xz()) && frame.in_shot(w.at, 1.6)
        });
        for w in &self.0 {
            let t = (frame.now - w.born).max(0.);
            let phase = w.at.x * 5.7 + w.at.z * 0.37 + w.born * 3.5;
            let side = w.out.cross(Vec3::Y);
            if w.fire {
                filings.scorch(frame, w.at, w.out, t, phase);
            }
            let mut cloud = |at: Vec3, width: f32, height: f32, grain: Grain, opacity: f32| {
                if frame.visible(at.xz()) && opacity > 0.009 {
                    dust.push(Dust {
                        at,
                        width,
                        height,
                        grain,
                        opacity,
                    });
                }
            };
            let u = t / 0.62;
            let fuel = (1. - u).powi(2) * (t * 17.).min(1.);
            if w.fire {
                let fade = (1. - u) * (t * 8.).min(1.);
                let at = w.at + Vec3::Y * (0.19 + 0.72 * u) + w.out * (0.08 + 0.14 * u);
                cloud(
                    at,
                    0.186 + 0.55 * u,
                    0.19 + 0.46 * u,
                    Grain::Char,
                    0.55 * fade,
                );
                cloud(
                    at - side * (0.036 + 0.16 * u) - Vec3::Y * 0.14,
                    0.22 + 0.46 * u,
                    0.24 + 0.29 * u,
                    Grain::Char,
                    0.38 * fade,
                );
            } else {
                // A short shower along the plank grain. The heaviest
                // splinters tumble back into the water before the mist goes.
                // Spray separates below the hit, not from the cannon mouth.
                for i in 0..14 {
                    let age = t - ((i * 7) % 15) as f32 * 0.005;
                    if !(0.0..0.39).contains(&age) {
                        continue;
                    }
                    let (s, c) = (phase + i as f32 * 3.74).sin_cos();
                    let v =
                        w.out * (1.67 + 0.54 * c) + side * (1.93 * s) + Vec3::Y * (2.07 + 0.93 * c);
                    let drop =
                        |a: f32| w.at + w.out * 0.074 + v * a - Vec3::Y * (0.21 + 7.9 * a * a);
                    let rim = Vec4::new(0.69, 0.88, 0.98, 0.66 * (1. - (age / 0.39).powi(2)));
                    let width = 0.006 + 0.0026 * (phase + i as f32 * 1.32).sin();
                    filings.ribbon(
                        frame,
                        drop((age - 0.012 - width * s).max(0.)),
                        drop(age),
                        Vec2::new(width * 0.5, width),
                        rim.with_w(0.),
                        rim,
                    );
                }
                for sign in [-1., 1.] {
                    let base = w.at + w.out * (0.11 + 0.42 * u) + side * sign * (0.08 + 0.34 * u);
                    cloud(
                        base + Vec3::Y * (0.23 * u - 0.18),
                        0.23 + 0.65 * u,
                        0.16 + 0.47 * u,
                        Grain::Water,
                        0.45 * fuel,
                    );
                }
                cloud(
                    w.at + Vec3::Y * (0.412 * u),
                    0.34 + 0.63 * u,
                    0.22 + 0.5 * u,
                    Grain::Char,
                    0.39 * fuel,
                );
            }
            for i in 0..if w.fire { 4 } else { 10 } {
                let (a, b) = (phase + i as f32 * 2.39996).sin_cos();
                let age = t - (i as f32 * 0.006);
                if age < 0. {
                    continue;
                }
                let speed =
                    w.out * (0.99 + b * 0.54) + side * (1.54 * a) + Vec3::Y * (1.75 + a * b * 2.39);
                if w.fire {
                    let fade = 1. - age / 0.38;
                    if fade <= 0. {
                        continue;
                    }
                    let step = speed * 0.73 + Vec3::Y * 0.63;
                    let tip = w.at + step * age - Vec3::Y * (age * age * 2.24);
                    filings.ribbon(
                        frame,
                        tip - step * 0.028,
                        tip,
                        Vec2::new(0.001, 0.011),
                        Vec4::new(1.48, 0.153, 0.002, 0.),
                        Vec4::new(2.44, 0.75, 0.028, 0.9 * fade),
                    );
                } else {
                    // A few larger pieces clear the mist before tumbling.
                    let launch = if i < 2 {
                        speed + Vec3::Y * 1.19 + w.out * 0.45
                    } else {
                        speed
                    };
                    let p = w.at + launch * age - Vec3::Y * (6.64 * age * age);
                    if p.y < w.at.y - 0.38 {
                        continue;
                    }
                    let (s, c) = (a + age * (13. + 21. * b)).sin_cos();
                    let edge = (side * c + w.out * s * 0.73 + Vec3::Y * s) * (0.084 + 0.051 * a);
                    let fade = (1. - u.powi(3)).clamp(0., 1.);
                    let face = Vec3::new(0.133, 0.049, 0.011)
                        .lerp(Vec3::new(0.67, 0.34, 0.13), 0.5 + 0.5 * c);
                    filings.ribbon(
                        frame,
                        p - edge * 0.4,
                        p + edge * 0.7,
                        Vec2::new(0.014 + 0.004 * b, 0.008),
                        (face * 0.41).extend(0.99 * fade),
                        face.extend(0.87 * fade),
                    );
                }
            }
        }
    }
}
