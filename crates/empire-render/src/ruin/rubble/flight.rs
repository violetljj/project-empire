//! A ballistic arc followed by a low, energy-losing bounce and a short
//! skid. Sample directly at the presentation time: pausing never advances
//! a shard, and a slow frame cannot tunnel through the ground.
use super::{ASHLAR, CHAR, Cut, Fabric, Footing, Grain, TILE, ground};
use bevy::prelude::*;
use empire_contracts::map::MapDocument;
use std::f32::consts::TAU;

const G: f32 = 21.;

pub(super) struct Shard {
    from: Vec3,
    to: Vec3,
    launch: f32,
    delay: f32,
    turn: f32,
    spin: f32,
    rebound: f32,
    extent: Vec3,
    colour: Vec3,
}

impl Shard {
    fn pose(&self, t: f32) -> (Vec3, Quat, bool) {
        let speed = (self.launch.powi(2) + 2. * G * (self.from.y - self.to.y).max(0.)).sqrt();
        let fall = (speed + self.launch) / G;
        let hop = 2. * speed * self.rebound / G;
        let u = (t / fall).min(1.);
        let v = ((t - fall) / hop).clamp(0., 1.);
        let skid = 0.68 * self.rebound;
        let travel = (1. - skid) * u + skid * (1. - (1. - v).powi(2));
        let up = 0.5 * G * (fall.powi(2) * u * (1. - u) + hop.powi(2) * v * (1. - v));
        let at = self.from.lerp(self.to, travel).with_y(self.from.y.lerp(self.to.y, u));
        let pitch = self.spin * ((fall - t).max(0.) + 0.45 * hop * (1. - v));
        (at + Vec3::Y * up, Quat::from_rotation_y(self.turn) * Quat::from_rotation_x(pitch), u == 1. && v == 1.)
    }

    /// None until launch; the last moving sample must still be published.
    pub(super) fn draw(&self, cut: &mut Cut, age: f32) -> Option<bool> {
        let t = age - self.delay;
        if t < 0. {
            return None;
        }
        let (at, rotation, settled) = self.pose(t);
        cut.spall(at, rotation, self.extent, self.colour);
        Some(settled)
    }
}

pub(super) fn eject(site: Footing, map: &MapDocument, seed: u32, collapsed: bool, damage: f32) -> Vec<Shard> {
    let mut grain = Grain(seed);
    let size = site.radius().clamp(0.54, 1.38);
    let field = site.fabric == Fabric::Field;
    let fabric = site.fabric == Fabric::Canvas;
    let count = if !collapsed {
        2 + (damage * 3.) as usize
    } else if field {
        5
    } else {
        7 + (size * site.progress * 13.) as usize
    };
    let hit = site.hotspot();
    let bearing = (hit - site.center).xz().to_angle();
    (0..count)
        .map(|i| {
            let roof = !field && site.progress > 0.58 && (!i.is_multiple_of(3) || !collapsed);
            let start = if collapsed {
                let along = grain.range(-0.84, 0.84);
                let (u, v) = match i % 4 {
                    0 => (along, -0.79),
                    1 => (0.79, along),
                    2 => (along, 0.79),
                    _ => (-0.79, along),
                };
                let h = if roof { 0.68 } else { 0.31 };
                let y = (site.height * site.progress * h).clamp(0.08, 4.5);
                site.center + site.rotation * Vec3::new(u * site.half.x, y, v * site.half.y)
            } else {
                hit + Vec2::from_angle(grain.next() * TAU).extend(0.).xzy() * 0.14
            };
            let radial = if collapsed { (start - site.center).xz().to_angle() } else { bearing };
            let dir = Vec2::from_angle(radial + grain.range(-0.63, 0.63));
            let fling = if field {
                0.22
            } else if collapsed {
                0.92
            } else {
                1.21
            };
            let across = dir * grain.range(0.46, 1.27) * fling * size;
            let w = size * grain.range(0.066, 0.163) * if collapsed { 1.17 } else { 0.82 };
            // Ashlar loses more energy at impact than a loose tile or a splinter.
            let (extent, colour, rebound) = if field || fabric || (site.fabric == Fabric::Timber && !roof) {
                (Vec3::new(1.73, 0.33, 0.42), CHAR * 2.8, 0.285)
            } else if roof && site.fabric == Fabric::Timber {
                (Vec3::new(1.16, 0.26, 0.89), TILE, 0.212)
            } else {
                (Vec3::new(1.21, 0.81, 0.96), ASHLAR, 0.128)
            };
            let extent = extent * w;
            let end = ground(map, start + across.extend(0.).xzy()) + Vec3::Y * extent.y * 0.43;
            let early = (if roof { 0.08 } else { 0.29 }) + grain.range(0., 0.23);
            Shard {
                from: start,
                to: end,
                launch: grain.range(0.36, 2.62),
                delay: if collapsed {
                    early
                } else if i == 0 {
                    0.
                } else {
                    grain.range(0., 0.084)
                },
                turn: grain.next() * TAU,
                spin: grain.range(-15., 16.),
                extent,
                rebound,
                colour: colour * grain.range(0.63, 1.16),
            }
        })
        .collect()
}

#[test]
fn second_arc_rebounds_above_the_footing_and_finishes_at_rest() {
    let test = Shard {
        from: Vec3::new(1., 3., 2.),
        to: Vec3::new(2., 1., 3.),
        launch: 1.,
        delay: 0.,
        turn: 0.,
        spin: 11.,
        rebound: 0.212,
        extent: Vec3::ONE,
        colour: TILE,
    };
    let impact = (1. + (1. + G * 4.).sqrt()) / G;
    assert!((test.pose(impact).0.y - 1.).abs() < 1e-4);
    let tile = test.pose(impact + 0.05).0.y;
    let ashlar = Shard { rebound: 0.128, ..test };
    assert!(tile > ashlar.pose(impact + 0.05).0.y);
    assert!(ashlar.pose(impact + 0.05).0.y > 1.);
    assert_eq!(ashlar.pose(2.).0, test.to);
    assert!(!test.pose(impact + 0.05).2);
    let (settled, angle, done) = test.pose(2.);
    assert!(done);
    assert_eq!(test.pose(2.), test.pose(3.));
    assert_eq!(test.draw(&mut Cut::default(), -0.01), None);
    assert_eq!(settled, test.to);
    assert_eq!(angle, Quat::IDENTITY);
}
