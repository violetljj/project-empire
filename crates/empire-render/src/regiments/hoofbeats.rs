//! Hoof prints are sampled along actual, visible travel, not at a fixed rate.
//! The simulation clock also drives their decay, including pause and replay.
use super::{Cues, Frame};
use crate::battlefield::{deck_height, ground_height, water_surface};
use crate::look::{CurrentPreset, Preset};
use crate::plumes::Plumes;
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use std::collections::{BTreeMap, VecDeque};

const STEP: f32 = 0.39;
const LIFE: f32 = 0.87;

struct Print {
    at: Vec3,
    birth: f32,
    side: f32,
    along: Vec3,
    charge: bool,
    pace: f32,
}

struct Rider {
    last: Vec3,
    remainder: f32,
    side: f32,
    visible: bool,
    prints: VecDeque<Print>,
}

#[derive(Default)]
pub(super) struct Trails {
    riders: BTreeMap<i32, Rider>,
    now: f32,
}

impl Trails {
    pub fn clear(&mut self) {
        self.riders.clear();
    }

    pub fn observe(&mut self, id: i32, at: Vec3, now: f32, charge: bool) {
        let rider = self.riders.entry(id).or_insert_with(|| Rider {
            last: at,
            remainder: (id as u32 % 11) as f32 * STEP / 11.,
            side: if id % 2 == 0 { 1. } else { -1. },
            visible: true,
            prints: VecDeque::new(),
        });
        rider.visible = true;
        let delta = (at - rider.last).with_y(0.);
        rider.last = at;
        let distance = delta.length();
        if now < self.now || now - self.now > LIFE || distance > 1.6 {
            rider.prints.clear();
            rider.remainder = 0.;
            return;
        }
        while rider.prints.front().is_some_and(|p| now - p.birth >= LIFE) {
            rider.prints.pop_front();
        }
        if now == self.now || distance < 1e-5 {
            return;
        }
        let dir = delta / distance;
        let pace = (distance / ((now - self.now) * 3.6)).clamp(0.23, 1.);
        rider.remainder += distance;
        while rider.remainder >= STEP {
            rider.remainder -= STEP;
            let side = rider.side;
            rider.side = -side;
            let birth = now - (now - self.now) * rider.remainder / distance;
            let foot = at - dir * (0.29 + rider.remainder) + dir.cross(Vec3::Y) * (side * 0.105);
            if rider.prints.len() >= 8 {
                rider.prints.pop_front();
            }
            rider.prints.push_back(Print { at: foot, birth, side, charge, along: dir, pace });
        }
    }

    pub fn finish_frame(&mut self, now: f32) {
        self.riders.retain(|_, rider| std::mem::take(&mut rider.visible));
        self.now = now;
    }

    pub(super) fn clip(&mut self, frame: &Frame) {
        for rider in self.riders.values_mut() {
            rider.prints.retain(|p| frame.visible(p.at.xz()));
        }
    }
}

pub(super) fn draw(
    mut commands: Commands,
    field: Option<Res<BattlefieldMap>>,
    cues: Res<Cues>,
    (reduced, look): (Res<crate::ReducedEffects>, Res<CurrentPreset>),
    mut batch: Local<Plumes>,
    mut meshes: ResMut<Assets<Mesh>>,
    (mut materials, weather): (ResMut<Assets<StandardMaterial>>, Res<crate::ruin::Turbulence>),
) {
    if let Some(field) = field {
        let winter = look.0 == Preset::WinterNight;
        for &(at, radius) in &cues.contacts {
            batch.contact(&field, at, radius);
        }
        for rider in cues.trails.riders.values() {
            for p in &rider.prints {
                let t = (cues.trails.now - p.birth) / LIFE;
                if reduced.0 && !p.charge {
                    continue;
                }
                let power = if reduced.0 {
                    0.42
                } else if p.charge {
                    1.
                } else {
                    0.55
                };
                let power = power * (0.42 + 0.58 * p.pace);
                let (x, z) = (p.at.x, p.at.z);
                let deck = deck_height(&field.document, x, z);
                if deck.is_none()
                    && let Some(y) = water_surface(&field.document, x, z)
                {
                    let u = t * 2.;
                    if u < 1. {
                        let at = Vec3::new(x + p.side * 0.09 * u, y + 0.032 + power * 0.74 * u * (1. - u), z);
                        batch.puff(at, 0.09 + 0.15 * u, 0.19 - 0.13 * u, [0.49, 0.73, 0.81, power * (1. - u)]);
                    }
                } else {
                    let base = p.at.with_y(deck.unwrap_or_else(|| ground_height(&field.document, x, z)) + 0.065);
                    // Directly under the hoof the crushed turf is dark. Behind it
                    // the sun catches the upper edge of each rolling dust pocket.
                    // Alternating puffs coalesce into a wake only at a gallop.
                    let surge = 1. - (1. - t).powi(3);
                    let falloff = power * (1. - t).powi(2);
                    let offset = Vec3::new(p.along.z, 0., -p.along.x) * (p.side * 0.18);
                    let drift = (offset - p.along * (0.08 + 0.14 * p.pace)) * surge;
                    let width = (0.128 + 0.472 * surge) * (0.52 + 0.48 * power);
                    if t < 0.44 {
                        batch.puff(base, width, width * 0.41, [0.07, 0.045, 0.03, falloff * (1. - t / 0.44)]);
                    }
                    // Fine dust lags the print, rises into the slipstream,
                    // then shears in the same breeze as the impact plumes.
                    let lift = (0.46 + 0.11 * p.side) * power * t * (1.58 - t);
                    let light = base + drift + Vec3::new(0.22 * t, lift, 0.165 * t);
                    let tint = if deck.is_some() {
                        [0.39, 0.34, 0.29]
                    } else if winter {
                        [0.68, 0.75, 0.84]
                    } else {
                        [0.42, 0.295, 0.18]
                    };
                    let opacity = falloff * (t * 12.).min(1.) * if deck.is_some() { 0.56 } else { 0.99 };
                    batch.puff(light, width, width * (0.57 + 0.14 * p.side), [tint[0], tint[1], tint[2], opacity]);
                }
            }
        }
        cues.impacts.clouds(&mut batch, winter);
    }
    batch.submit(&mut commands, &mut meshes, &mut materials, &weather);
}

#[test]
fn pause_holds_the_cloud_but_losing_sight_or_seeking_removes_it() {
    let mut tracks = Trails::default();
    for (t, x) in [(1., 0.), (1.2, 0.8), (1.2, 0.8)] {
        tracks.observe(11, Vec3::X * x, t, true);
        tracks.finish_frame(t);
    }
    let steps = &tracks.riders[&11].prints;
    assert_eq!(steps.len(), 2);
    assert!(steps[0].birth < steps[1].birth && steps[0].side != steps[1].side);
    tracks.observe(11, Vec3::X, 0.2, false);
    tracks.finish_frame(0.2);
    assert!(tracks.riders[&11].prints.is_empty());
    tracks.finish_frame(0.3);
    assert!(tracks.riders.is_empty());
}
