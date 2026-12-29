//! The two long skirts are not a rider's mantle. Each quarter hangs
//! from the saddle and catches the leg under it, then settles by gravity.
use super::{Drive, OnceLock, Palette, Score, score};
use crate::vat::live::{PoseClock, exchange, hooves, smooth};
use bevy::prelude::*;

const KNIGHT: &str = "v2_knight_west_europe";
const HERALD: &str = "v2_standard_bearer_heavy_cavalry_west_europe";
// As in hooves::read: positive X fore, negative X fore, then hind.
const ROWS: [usize; 4] = [4, 10, 5, 11];
const FORE: f32 = 0.550;
const HIND: f32 = 0.592;
const HEM: f32 = 318. / 1000.; // Measured skirt edge, in thousandths of a tile.

fn available() -> bool {
    // The fallback diagnostic pipeline treats a secondary mantle joint
    // as rider mass. Keep that A/B on its original rigid weight.
    static MOUNT: OnceLock<bool> = OnceLock::new();
    *MOUNT.get_or_init(|| std::env::var("EMPIRE_LAB_GENERIC_MOUNT").as_deref() != Ok("1"))
}

pub(in crate::vat::live) fn caparison(score: Score) -> bool {
    static CUTS: OnceLock<[Option<&super::Guide>; 2]> = OnceLock::new();
    let Some(marks) = score.marks else {
        return false;
    };
    super::enabled()
        && available()
        && CUTS
            .get_or_init(|| [KNIGHT, HERALD].map(score::guide))
            .iter()
            .flatten()
            .any(|&m| std::ptr::eq(m, marks))
}

#[derive(Clone, Copy)]
pub(in crate::vat::live) enum Pattern {
    Full,
    Rear,
}

impl Pattern {
    // Shipped LOD0 island boundaries, before formation compaction.
    // Legs, plate, the lining and the appliquéd crosses all report 17.
    // Require the cut AND landmarks; a rebake can safely fail closed.
    pub(in crate::vat::live) fn fit(v: &[[f32; 3]]) -> Option<Self> {
        if !available() {
            return None;
        }
        let at = |i: usize, p: [f32; 3]| Vec3::from(v[i]).distance_squared(Vec3::from(p)) < 1e-6;
        match v.len() {
            51900
                if at(42409, [0.202, 0.517, -0.368])
                    && at(42776, [0.031, 0.410, 0.446])
                    && at(51899, [-0.221, 0.472, -0.325]) =>
            {
                Some(Self::Full)
            }
            61357
                if at(38603, [-0.203, 0.636, -0.339])
                    && at(43776, [-0.231, 0.375, -0.225])
                    && at(61356, [-0.046, 0.575, -0.531]) =>
            {
                Some(Self::Rear)
            }
            _ => None,
        }
    }

    pub(in crate::vat::live) fn weights(self, i: usize, p: Vec3, code: u8) -> Option<[u8; 4]> {
        if code != 17 {
            return None;
        }
        let rear = p.z < 0.;
        match self {
            Self::Full if i >= 42409 => {}
            Self::Rear if i >= 38603 && p.z < -0.075 => {}
            _ => return None,
        }
        let rail = if rear { HIND } else { FORE };
        if p.y >= rail {
            return None;
        }
        // Fade across the full drop, not by material. Both faces of the
        // piping turn together. Leave the girth, tail slit and neck tied.
        let t = ((rail - p.y) / (rail - HEM)).min(1.);
        let fall = t * t * (2. - t);
        let across = ((p.x.abs() - 0.012) / 0.171).clamp(0., 1.);
        let edge = 0.62 + 0.38 * smooth(0.03, 0.285, p.z.abs());
        let amount = (255. * fall * across * edge).round() as u8;
        if amount == 0 {
            // Still a skirt: never let the planted hoof pull a central hem.
            return Some([1, 1, 255, 0]);
        }
        let joint = ROWS[usize::from(p.x < 0.) + 2 * usize::from(rear)];
        Some([1, joint as u8, amount, 0])
    }
}

// The two takes share walk #1 and the same lagged canter as contact.rs.
// Millimetres above ground give the four actual flexion pulses, including
// uneven leads. No wall clock or synthetic cyclic flap while stationary.
pub(in crate::vat::live) fn pressure(clock: &PoseClock, lag: f32) -> [u8; 4] {
    let tag = clock.tag.value;
    if tag < 0xc000_0000 {
        return [0; 4];
    }
    let clip = tag & 7;
    let phase = ((tag >> 14) & 1023) as f32 / 1024.;
    let t = if clip == 1 {
        phase
    } else {
        (1. + phase - lag).fract()
    };
    hooves::read(clock, clip, t).map_or([0; 4], |feet| feet.map(|p| (p.y * 1000.).round() as u8))
}

pub(super) fn seat(out: &mut Palette) {
    for j in ROWS {
        out[j] = out[1];
    }
}

#[derive(Default)]
struct Quarter {
    angle: Vec2,
    rate: Vec2,
}

#[derive(Default)]
pub(super) struct Skirt {
    wind: f32,
    quarters: [Quarter; 4],
}

impl Skirt {
    fn advance(&mut self, d: Drive, dt: f32) {
        let pace = (d.velocity.z / 2.40).clamp(-0.4, 1.);
        let drift = (d.velocity.x / 2.40).clamp(-1., 1.);
        let yaw = (d.turn / 6.).clamp(-1., 1.);
        let steps = (120. * dt).ceil().max(1.) as usize;
        let h = dt / steps as f32;
        let carry = 1. - (-10. * h).exp();
        for _ in 0..steps {
            // Acceleration tugs backwards. On braking the lower edge
            // passes the girth once, then hangs straight under its rail.
            self.wind += (pace - self.wind) * carry;
            let drag = 0.123 * pace + 0.245 * (pace - self.wind);
            for (i, q) in self.quarters.iter_mut().enumerate() {
                let side = if i.is_multiple_of(2) { 1. } else { -1. };
                let front = i < 2;
                let lift = smooth(12., 148., f32::from(d.lift[i]));
                let cross = -0.068 * drift + yaw * if front { -0.050 } else { 0.085 };
                let spread =
                    (0.045 * self.wind.abs() + 0.104 * lift + side * cross).clamp(-0.015, 0.16);
                let sweep = drag * if front { 0.76 } else { 1. } - 0.044 * lift;
                let target = Vec2::new(sweep.clamp(-0.16, 0.19), side * spread);
                // Heavy wool, not an undamped spring. Bounded substeps
                // keep a long frame from flipping an edge through a hock.
                q.rate += ((target - q.angle) * 340. - q.rate * 25.) * h;
                q.angle += q.rate * h;
            }
        }
    }

    pub(super) fn play(&mut self, d: Drive, dt: f32, out: &mut Palette) {
        if dt > 0. {
            self.advance(d, dt);
        }
        for (i, (&j, quarter)) in ROWS.iter().zip(&self.quarters).enumerate() {
            let a = quarter.angle;
            if a.length_squared() < 1e-8 {
                continue;
            }
            let side = if i.is_multiple_of(2) { 1. } else { -1. };
            let (y, z) = if i < 2 { (FORE, 0.354) } else { (HIND, -0.237) };
            let pin = super::pose(&out[1], Vec3::new(0.19 * side, y, z));
            // A row is shared by a whole quarter. A single rigid
            // pivot would pitch the distant corners up like a door.
            // Most of the sweep belongs to each thread's own drop.
            let q = Quat::from_rotation_z(a.y) * Quat::from_rotation_x(0.25 * a.x);
            let (s, c) = a.x.sin_cos();
            let pull = Vec3::new(0., 1. - c, -s) * (0.75 * (y - HEM));
            exchange::transform(&mut out[j], q, pin - q * pin + pull);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::vat::live::drape::{Drape, Frame, flexible, pose};
    use bevy::mesh::MeshTag;

    #[test]
    fn the_coat_and_its_piping_follow_neither_plate_nor_hoof() {
        let hem = Vec3::new(0.210, 0.31, -0.36);
        let full = Pattern::Full;
        let badge = full.weights(51899, hem.with_y(0.457), 17).unwrap();
        assert_eq!(full.weights(42409, hem, 17), Some([1, 5, 255, 0]));
        assert_eq!(
            full.weights(42409, hem.with_z(0.28), 17),
            Some([1, 4, 255, 0])
        );
        assert_eq!(badge[1], 5);
        assert!((75..=155).contains(&badge[2]));
        assert_eq!(full.weights(42408, hem, 17), None);
        assert_eq!(full.weights(42409, hem.with_y(0.61), 17), None);
        assert_eq!(
            full.weights(42409, hem.with_x(0.), 17),
            Some([1, 1, 255, 0])
        );
        assert_eq!(
            Pattern::Rear.weights(43776, hem.with_x(-0.215), 17),
            Some([1, 11, 255, 0])
        );
        assert_eq!(Pattern::Rear.weights(43776, hem.with_z(0.27), 17), None);
        for joint in [18, 33, 34, 51, 255] {
            assert_eq!(full.weights(42776, hem, joint), None);
        }
        assert!(Pattern::fit(&[]).is_none());
        assert!(Pattern::fit(&vec![[0.; 3]; 51900]).is_none());
    }

    #[test]
    fn leg_pressure_follows_the_issued_canter_not_a_second_clock() {
        for id in [KNIGHT, HERALD] {
            let mut clock = PoseClock::new(MeshTag::new(0));
            clock.score.marks = score::guide(id);
            assert!(!flexible(clock.score));
            assert_eq!(pressure(&clock, 0.25), [0; 4]);
            clock.tag.value = 0xc000_0005 | (256 << 14);
            assert_eq!(pressure(&clock, 0.25), [155, 79, 67, 7]);
            if super::super::enabled() && available() {
                assert!(caparison(clock.score));
            }
            clock.score.marks = score::guide("v2_templar_paladin_west_europe");
            assert!(!caparison(clock.score));
        }
    }

    #[test]
    fn heavy_drop_passes_the_seat_once_on_braking_and_then_sleeps() {
        for fps in [30, 60, 144] {
            let mut skirt = Skirt::default();
            let moving = Drive {
                velocity: Vec3::Z * 2.4,
                ..default()
            };
            let dt = 1. / fps as f32;
            for _ in 0..fps {
                skirt.advance(moving, dt);
            }
            assert!((skirt.quarters[2].angle.x - 0.123).abs() < 0.002);
            let mut forward = 0f32;
            let mut recrossed = false;
            for _ in 0..fps {
                skirt.advance(default(), dt);
                let tilt = skirt.quarters[2].angle.x;
                forward = forward.min(tilt);
                recrossed |= forward < -0.01 && tilt > 0.004;
            }
            assert!((-0.106..-0.087).contains(&forward));
            assert!(!recrossed);
            assert!(skirt.quarters.iter().all(|q| q.angle.length() < 0.0001));
        }
    }

    #[test]
    fn pause_holds_a_turn_and_reset_restores_the_seat_without_moving_steel() {
        if !super::super::enabled() || !available() {
            return;
        }
        let mut drape = Drape::default();
        let mut f = Frame {
            tail: Some(Drive {
                turn: 5.,
                velocity: Vec3::Z * 2.2,
                lift: [0, 60, 142, 12],
                ..default()
            }),
            enabled: true,
            dt: 0.05,
            ..default()
        };
        f.score.marks = score::guide(KNIGHT);
        let mut rows = [[0., 0., 0., 1., 0., 0., 0., 0.85]; 18];
        rows[1][5] = 0.032;
        let initial = rows;
        for _ in 0..5 {
            drape.play(f, &mut rows);
        }
        let bent = rows;
        let hem = Vec3::new(0.21, 0.305, -0.37);
        let delta = pose(&rows[5], hem) - pose(&rows[1], hem);
        assert!(delta.x > 0.015 && delta.z < -0.012 && delta.length() < 0.075);
        for i in [1, 2, 3, 7, 8, 9, 13, 15, 16, 17] {
            assert_eq!(rows[i], initial[i]);
        }
        f.dt = 0.;
        f.tail = Some(default());
        drape.play(f, &mut rows);
        assert_eq!(rows, bent);
        f.tail = None; // reduced effects
        drape.play(f, &mut rows);
        assert!(ROWS.iter().all(|&j| rows[j] == rows[1]));
        assert!(drape.skirt.is_none());
        f.reset = true;
        f.tail = Some(default());
        drape.play(f, &mut rows);
        assert!(ROWS.iter().all(|&j| rows[j] == rows[1]));
        assert!(drape.skirt.is_none());
    }
}
