//! An observed first step, not an order or a sound, lights the pan. Store
//! the muzzle in world space so smoke stays behind a horse or heeling deck.
use super::{Dust, Frame, Impacts, dust::Grain};
use bevy::prelude::*;
use empire_contracts::generated::SIM_TPS;

#[derive(Clone, Copy)]
pub(in crate::regiments) struct Report {
    pub id: i32,
    pub tick: u32,
    pub muzzle: Vec3,
    pub direction: Vec3,
    pub small: bool,
}

impl Report {
    fn age(self, now: f32) -> f32 {
        now - self.tick as f32 / SIM_TPS as f32
    }

    fn life(self) -> f32 {
        if self.small { 0.46 } else { 0.72 }
    }

    fn clear(self, frame: &Frame) -> bool {
        frame.visible(self.muzzle.xz()) && frame.in_shot(self.muzzle, 1.25)
    }
}

impl Impacts {
    pub(in crate::regiments) fn fire(&mut self, frame: &Frame, report: Report) {
        if !frame.reduced && report.clear(frame) {
            self.ignite(frame.now, report);
        }
    }

    fn ignite(&mut self, now: f32, report: Report) {
        if self.powder.len() < 32
            && (-0.001..0.099).contains(&report.age(now))
            && !self
                .powder
                .iter()
                .any(|s| s.id == report.id && s.tick == report.tick)
        {
            self.powder.push(report);
        }
    }

    pub(super) fn smoke(&mut self, frame: &Frame) {
        if frame.reduced {
            self.powder.clear();
            return;
        }
        self.powder
            .retain(|s| s.age(frame.now) < s.life() && s.clear(frame));
        for &s in &self.powder {
            let age = s.age(frame.now).max(0.);
            let size = if s.small { 0.54 } else { 1. };
            let flash = if s.small { 0.061 } else { 0.094 };
            let axis = s.direction;
            if age < flash {
                let power = 1. - age / flash;
                let jet = axis * (0.48 * size * (1.12 - power * 0.48));
                let pulse = (0.32 + 0.68 * power) * size;
                self.filings.discharge(frame, s.muzzle, jet, pulse, power);
            }
            let seed = (s.id as u32).wrapping_mul(0x9e37_79b9) >> 16;
            let angle = seed as f32 * (std::f32::consts::TAU / 65536.);
            let side = axis.cross(Vec3::Y);
            for i in 0..if s.small { 3 } else { 5 } {
                let n = i as f32;
                let t = (age - 0.015 * (n + 1.)) / (s.life() - 0.015 * (n + 1.));
                if !(0.0..1.).contains(&t) {
                    continue;
                }
                let (a, b) = (angle + 2.4 * n).sin_cos();
                let front = (0.21 + 0.121 * n) * (1. - (-8.5 * t).exp());
                let lift = t * (0.44 + 0.12 * b) + 0.023 * a;
                let curl = side * (a * (0.034 + 0.18 * t));
                let at = s.muzzle
                    + size * (axis * front + Vec3::Y * lift + curl)
                    + Vec3::X * (age * 0.12);
                if frame.visible(at.xz()) {
                    let width = size * (0.068 + 0.16 * t.sqrt()) * (1. + 0.18 * b);
                    self.dust.push(Dust {
                        at,
                        width,
                        height: width * 0.91,
                        grain: Grain::Powder,
                        opacity: (1. - t).powi(2) * (t * 12.).min(1.) * 0.43,
                    });
                }
            }
        }
    }
}

#[test]
fn no_double_flash_while_paused_or_late_smoke_after_a_cut() {
    let mut impacts = Impacts::default();
    let report = Report {
        id: 1,
        tick: SIM_TPS,
        muzzle: Vec3::ZERO,
        direction: Vec3::Z,
        small: true,
    };
    impacts.ignite(1., report);
    impacts.ignite(1., report);
    impacts.ignite(1.1, Report { id: 2, ..report });
    assert_eq!(impacts.powder.len(), 1);
    impacts.ignite(1.02, Report { id: 3, ..report });
    assert_eq!(impacts.powder.len(), 2);
    impacts.clear();
    assert!(impacts.powder.is_empty());
}
