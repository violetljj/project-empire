//! Measured V2 shields. All in actor-local GLB space, +Z forward.
//! Follow the authored guard and the live, superimposed arm transform.
//! The optional counterturn happens around the elbow, not the shield boss:
//! the glove, shield and strapped forearm stay on the same chain.
use super::{Palette, exchange::transform};
use crate::vat::score::{self, Score};
use bevy::prelude::*;
use std::{collections::HashMap, sync::OnceLock};

type Samples = (i16, i16, Vec<[i16; 18]>);

fn tracks(score: Score) -> Option<&'static Samples> {
    // Guide is in the immutable, process-lifetime score table. Use its
    // identity rather than guessing from joint 9 (also the rein hand).
    static SHIELDS: OnceLock<HashMap<usize, Samples>> = OnceLock::new();
    let guide = score.marks?;
    SHIELDS
        .get_or_init(|| {
            let data: HashMap<String, Samples> =
                serde_json::from_str(include_str!("buckler/faces.json"))
                    .expect("compiled shield tracks");
            data.into_iter()
                .map(|(name, samples)| {
                    let guide = score::guide(&name).expect("shield requires corresponding take");
                    (std::ptr::from_ref(guide) as usize, samples)
                })
                .collect()
        })
        .get(&(std::ptr::from_ref(guide) as usize))
}

fn rotation(row: &[f32; 8]) -> Quat {
    Quat::from_xyzw(row[0], row[1], row[2], row[3])
}

fn offset(row: &[f32; 8]) -> Vec3 {
    Vec3::from_slice(&row[4..7])
}

#[derive(Clone, Copy, Debug)]
pub(super) struct Face {
    pub centre: Vec3,
    pub normal: Vec3,
    pub radius: f32,
    height: f32,
    side: Vec3,
    up: Vec3,
    elbow: Vec3,
}

pub(super) fn face(score: Score, phase: Option<f32>, pose: &Palette) -> Option<Face> {
    let &(x, y, ref keys) = tracks(score)?;
    let last = keys.len() - 1;
    let t = phase
        .filter(|_| last > 0)
        .map_or(0., |p| 1. + p.clamp(0., 1.) * (last - 1) as f32);
    let (a, b) = (&keys[t as usize], &keys[(t as usize + 1).min(last)]);
    let at = |k: usize| {
        let xyz = |key: &[i16; 18]| Vec3::new(key[k] as f32, key[k + 1] as f32, key[k + 2] as f32);
        xyz(a).lerp(xyz(b), t.fract()) * 0.001
    };
    let q = rotation(&pose[9]);
    let side = q * (at(6) - at(3)).try_normalize()?;
    let normal = side.cross(q * (at(9) - at(12))).try_normalize()?;
    Some(Face {
        centre: q * at(0) + offset(&pose[9]),
        normal,
        radius: x as f32 * 0.001,
        height: y as f32 * 0.001,
        side,
        up: normal.cross(side),
        elbow: rotation(&pose[8]) * at(15) + offset(&pose[8]),
    })
}

impl Face {
    pub fn after(&self, old: &Palette, new: &Palette) -> Face {
        let turn = |j: usize| rotation(&new[j]) * rotation(&old[j]).inverse();
        let move_at = |j: usize, p: Vec3| turn(j) * (p - offset(&old[j])) + offset(&new[j]);
        let q = turn(9);
        Face {
            centre: move_at(9, self.centre),
            elbow: move_at(8, self.elbow),
            normal: q * self.normal,
            side: q * self.side,
            up: q * self.up,
            ..*self
        }
    }

    // Clip a blade to the rim in face coordinates. A plane-only test
    // catches weapons passing *beside* a shield. A tip-only test loses
    // long shafts or nearly parallel edges scraping along its surface.
    fn span(&self, a: Vec3, b: Vec3, pad: f32) -> Option<(f32, f32)> {
        let project = |p: Vec3| {
            let v = p - self.centre;
            Vec2::new(
                v.dot(self.side) / (self.radius + pad),
                v.dot(self.up) / (self.height + pad),
            )
        };
        let (a, b) = (project(a), project(b));
        let d = b - a;
        let (mut lo, mut hi) = (0_f32, 1_f32);
        let mut clip = |x: f32, dx: f32, wall: f32| {
            if dx.abs() < 1e-6 {
                return x <= wall;
            }
            let t = (wall - x) / dx;
            if dx > 0. {
                hi = hi.min(t);
            } else {
                lo = lo.max(t);
            }
            lo <= hi
        };
        if !clip(a.y, d.y, 1.) || !clip(-a.y, -d.y, 1.) {
            return None;
        }
        for s in [-1., 1.] {
            if !clip(s * a.x, s * d.x, 1.) {
                return None;
            }
            if self.height > 0.32 {
                // Both kite and pavise have broad upper corners. The
                // narrower kite additionally tapers towards its foot.
                if self.radius < 0.17 && !clip(s * a.x - 0.67 * a.y, s * d.x - 0.67 * d.y, 1.) {
                    return None;
                }
            } else if !clip(s * a.x + a.y, s * d.x + d.y, 1.415)
                || !clip(s * a.x - a.y, s * d.x - d.y, 1.415)
            {
                return None;
            }
        }
        Some((lo, hi))
    }

    pub fn barrier(&self, a: Vec3, b: Vec3) -> Option<Vec3> {
        let az = (a - self.centre).dot(self.normal);
        let bz = (b - self.centre).dot(self.normal);
        if az.min(bz) > 0.039 || az.max(bz) < -0.012 {
            return None;
        }
        let (lo, hi) = self.span(a, b, 0.015)?;
        let t = if (az - bz).abs() < 1e-6 {
            (lo + hi) * 0.5
        } else {
            (az / (az - bz)).clamp(lo, hi)
        };
        let p = a.lerp(b, t);
        let z = (p - self.centre).dot(self.normal);
        (-0.012..=0.039).contains(&z).then_some(p - z * self.normal)
    }

    // Perpendicular depth only inside the physical rim, not the wider
    // interception band. A blade completely behind is not a parry.
    pub fn depth(&self, a: Vec3, b: Vec3) -> f32 {
        let Some((lo, hi)) = self.span(a, b, 0.) else {
            return 0.;
        };
        let z = |t| (a.lerp(b, t) - self.centre).dot(self.normal);
        let (l, r) = (z(lo), z(hi));
        if l.max(r) < 0. {
            0.
        } else {
            (-l.min(r)).max(0.)
        }
    }

    // For the *response* search after an interception, burying the
    // entire edge on the other side must never count as a way out.
    pub fn obstruction(&self, a: Vec3, b: Vec3) -> f32 {
        let Some((lo, hi)) = self.span(a, b, 0.011) else {
            return 0.;
        };
        let z = |t| (a.lerp(b, t) - self.centre).dot(self.normal);
        (0.014 - z(lo).min(z(hi))).max(0.)
    }
}

#[derive(Default)]
pub(super) struct Guard {
    lift: f32,
    twist: f32,
    reach: f32,
    timer: f32,
    pulse: f32,
    loaded: bool,
}

impl Guard {
    pub fn play(
        &mut self,
        id: u32,
        face: Option<Face>,
        contact: Option<Vec3>,
        dt: f32,
        reset: bool,
        out: &mut Palette,
    ) {
        if reset || face.is_none() {
            *self = Self::default();
        }
        let Some(f) = face else {
            return;
        };
        let dt = dt.clamp(0., 0.08);
        if let Some(p) = contact {
            if !self.loaded {
                self.loaded = true;
                self.pulse = 1.;
                let offset = (p - f.centre).dot(f.side);
                let elevation = (p - f.centre).dot(f.up) / f.height;
                // A high cut meets the rim; on low strikes do not lever
                // the foot of a long shield forward through the blade.
                self.reach = (0.86 + 0.58 * elevation).clamp(0.24, 1.16);
                // Yield on the struck side. For a centre hit cant
                // outwards, away from the sword hand.
                self.twist = (0.32 + 0.86 * offset / f.radius).clamp(-1., 1.);
                trace!(target:"empire_client::render::buckler",
                    "shield id={} offset={:.3} elevation={:.3} turn={:.3}",id,offset,elevation,self.twist);
            }
            self.timer = 0.10;
        } else {
            self.timer = (self.timer - dt).max(0.);
            self.loaded = self.timer > 0.;
        }
        if !self.loaded && self.lift < 0.001 {
            self.lift = 0.;
            return;
        }
        // Exponential release: one impulse per sustained bind, not
        // repeated twitching at the VAT frame rate.
        let (target, rate) = if self.loaded { (1., 27.) } else { (0., 10.) };
        self.lift += (target - self.lift) * (1. - (-rate * dt).exp());
        self.pulse *= (-12. * dt).exp();
        let recoil = self.lift * self.pulse;
        let turn = self.twist * (0.124 * self.lift + 0.26 * recoil);
        let raise = self.reach * (0.195 * self.lift + 0.12 * recoil);
        let q = Quat::from_axis_angle(f.up, turn) * Quat::from_axis_angle(f.side, -raise);
        let shift = f.elbow - q * f.elbow;
        for row in &mut out[8..=9] {
            transform(row, q, shift);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const AEGIS: &str = "v2_shield_swordsman_west_europe";
    const NEUTRAL: Palette = [[0., 0., 0., 1., 0., 0., 0., 1.]; super::super::ROWS];

    fn fitted(id: &str) -> Score {
        let mut take: Score = default();
        take.marks = score::guide(id);
        assert!(take.marks.is_some(), "{id}");
        take
    }

    #[test]
    fn only_measured_shields_follow_the_original_guard() {
        let samples: HashMap<String, Samples> =
            serde_json::from_str(include_str!("buckler/faces.json")).expect("shield tracks");
        for (id, (_, _, keys)) in samples {
            let take = fitted(&id);
            assert_eq!(keys.len(), take.marks.expect("guide").0.len() + 1);
            for i in 0..=60 {
                let shield = face(take, Some(i as f32 / 60.), &NEUTRAL).expect("fitted shield");
                assert!(shield.normal.z > 0.80 && shield.normal.is_normalized());
                assert!(shield.radius > 0.11 && shield.height > 0.11);
            }
        }
        let take = fitted(AEGIS);
        let raised = face(take, Some(0.30), &NEUTRAL).expect("raised");
        let idle = face(take, None, &NEUTRAL).expect("ready");
        assert!(raised.centre.z - idle.centre.z > 0.19);
        assert!(face(fitted("v2_knight_west_europe"), Some(0.3), &NEUTRAL).is_none());
    }

    #[test]
    fn clipping_uses_the_finite_rim_and_both_ends() {
        let f = face(fitted(AEGIS), None, &NEUTRAL).expect("ready");
        let a = f.centre + f.normal * 0.30;
        let b = f.centre - f.normal * 0.10;
        for (x, y) in [(a, b), (b, a)] {
            assert!(f.barrier(x, y).expect("hit").distance(f.centre) < 1e-5);
            assert!((f.depth(x, y) - 0.10).abs() < 1e-5);
        }
        let miss = f.side * (f.radius + 0.05);
        assert!(f.barrier(a + miss, b + miss).is_none());
        assert_eq!(f.depth(a + miss, b + miss), 0.);
        assert!(f.barrier(b, b - f.normal).is_none());
        let glancing = f.centre + f.normal * 0.02;
        assert!(f.barrier(glancing - f.side, glancing + f.side).is_some());
        assert_eq!(f.depth(glancing - f.side, glancing + f.side), 0.);
    }

    #[test]
    fn glove_tracks_the_guard_without_moving_the_other_arm() {
        let take = fitted(AEGIS);
        let f = face(take, None, &NEUTRAL).expect("ready");
        let mut guard = Guard::default();
        let mut pose = NEUTRAL;
        for i in 0..90 {
            pose = NEUTRAL;
            guard.play(
                3,
                Some(f),
                (i < 8).then_some(f.centre + f.side * 0.06),
                1. / 60.,
                false,
                &mut pose,
            );
            assert_eq!(&pose[..8], &NEUTRAL[..8]);
            assert_eq!(&pose[10..], &NEUTRAL[10..]);
            assert_eq!(pose[8], pose[9]);
            if i == 6 {
                let now = f.after(&NEUTRAL, &pose);
                let new = face(take, None, &pose).expect("raised");
                assert!(now.centre.distance(new.centre) < 1e-5);
                assert!(now.normal.distance(new.normal) < 1e-5);
                assert!(now.elbow.distance(f.elbow) < 1e-5);
                assert!(now.centre.y > f.centre.y + 0.02);
            }
        }
        assert_eq!(pose, NEUTRAL);
    }
}
