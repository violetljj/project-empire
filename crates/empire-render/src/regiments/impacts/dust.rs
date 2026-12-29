//! A foot plants before a falling body reaches the ground. Keep those beats
//! separate: a short, dark scrape and a lower, later wake of sunlit dust.
use super::{Frame, Hit, Impacts, Vec3, Weight, deck_height};
use crate::{battlefield::ground_height, plumes::Plumes};
use bevy::math::Vec3Swizzles;

#[derive(Clone, Copy)]
pub(super) enum Grain {
    Powder,
    Water,
    Char,
    Stone,
    Loam,
    Silt,
}

impl Grain {
    fn tint(self, winter: bool) -> [f32; 3] {
        match self {
            Self::Powder => [0.54, 0.53, 0.50],
            Self::Water => [0.56, 0.75, 0.83],
            Self::Char => [0.109, 0.082, 0.066],
            Self::Stone => [0.39, 0.34, 0.29],
            Self::Loam if winter => [0.24, 0.27, 0.32],
            Self::Silt if winter => [0.68, 0.75, 0.84],
            Self::Loam => [0.17, 0.104, 0.055],
            Self::Silt => [0.42, 0.295, 0.18],
        }
    }
}

pub(super) struct Dust {
    pub(super) at: Vec3,
    pub(super) width: f32,
    pub(super) height: f32,
    pub(super) grain: Grain,
    pub(super) opacity: f32,
}

impl Impacts {
    /// Share one lit draw with hoof prints, even in a full charge.
    pub(in crate::regiments) fn clouds(&self, batch: &mut Plumes, winter: bool) {
        for cloud in &self.dust {
            let [r, g, b] = cloud.grain.tint(winter);
            batch.puff(cloud.at, cloud.width, cloud.height, [r, g, b, cloud.opacity]);
        }
    }
}

impl Hit {
    fn wake(&self, age: f32, i: usize, jitter: f32) -> Option<f32> {
        let delay = if self.weight == Weight::Fall && i >= 2 && !self.wet { 0.20 + 0.058 * jitter } else { 0. };
        let life = (self.weight.life() - delay) * (0.88 + 0.12 * jitter);
        let t = (age - delay) / life;
        (0.0..1.0).contains(&t).then_some(t)
    }

    pub(super) fn scatter(&self, frame: &Frame, age: f32, emphasis: f32, out: &mut Vec<Dust>) {
        let map = &frame.field.document;
        let base = self.at;
        let stone = deck_height(map, base.x, base.z).is_some();
        let power = self.weight.strength() * emphasis.sqrt();
        let light = matches!(self.weight, Weight::Footing | Weight::Blow);
        let count = if frame.reduced || self.weight == Weight::Footing {
            1
        } else if light {
            3
        } else if power > 0.65 {
            7
        } else {
            4
        };
        let seed = base.x * 5.7 + base.z * 0.37 + self.born * 3.5;
        for i in 0..count {
            let (a, b) = (seed + i as f32 * 2.4).sin_cos();
            let Some(t) = self.wake(age, i, b) else { continue };
            let coarse = !self.wet && count > 1 && i % 3 == 0;
            let energy = (1. - (1. - t).powi(3)) * power;
            let spread = if stone {
                0.55
            } else if coarse {
                0.78
            } else {
                0.88
            };
            let mut at = base + self.fan(a, b) * (0.08 + spread * energy);
            if !coarse && !self.wet {
                at += Vec3::new(0.22, 0., 0.165) * t;
            }
            if !frame.visible(at.xz()) {
                continue;
            }
            // Don't let a scrape sail off a bridge or vanish into a slope.
            if stone {
                let Some(y) = deck_height(map, at.x, at.z) else { continue };
                at.y = y + 0.05;
            } else if !self.wet {
                at.y = ground_height(map, at.x, at.z) + 0.05;
            }
            let rise = if self.wet {
                t * (1. - t) * 1.58
            } else if coarse {
                let u = (t / 0.50).min(1.);
                (0.82 + 0.21 * a) * power * u * (1. - u)
            } else {
                (0.27 + 0.10 * a) * energy
            };
            let grain = if self.wet {
                Grain::Water
            } else if stone {
                Grain::Stone
            } else if coarse {
                Grain::Loam
            } else {
                Grain::Silt
            };
            let fade = (1. - t).powi(2) * (t * 10.).min(1.) * emphasis;
            let width = (0.21 + 0.68 * t.sqrt()) * (0.55 + 0.61 * power) * (1. + 0.26 * b);
            let width = if coarse {
                width * 0.48
            } else if light {
                width * 0.64
            } else {
                width
            };
            let density = if stone {
                0.40
            } else if light {
                0.59
            } else {
                0.69
            };
            out.push(Dust {
                at: at + Vec3::Y * rise,
                width,
                height: width * (0.44 + 0.13 * a),
                grain,
                opacity: density * power * fade,
            });
        }
    }
}

#[test]
fn a_fall_has_a_second_beat_but_a_splash_does_not() {
    let mut hit = Hit { at: Vec3::ZERO, weight: Weight::Fall, drive: None, born: 0., wet: false };
    assert!(hit.wake(0.10, 1, 0.).is_some());
    assert!(hit.wake(0.10, 3, 0.).is_none());
    assert!(hit.wake(0.30, 3, 0.).is_some());
    assert!(hit.wake(hit.weight.life(), 3, 1.).is_none());
    hit.wet = true;
    assert!(hit.wake(0.10, 3, 0.).is_some());
}
