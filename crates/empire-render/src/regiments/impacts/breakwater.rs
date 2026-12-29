//! The first forefoot digs in; the wings close a little later. Mark only
//! ground under visible riders actually in that troop, not a nominal rank.
use super::{Dust, Filings, Frame, deck_height, dust::Grain, on_ground, water_surface};
use bevy::prelude::*;

const LIFE: f32 = 1.82;
const LIMIT: usize = 36;

#[derive(Default)]
pub(super) struct Brakes(Vec<Skid>);

struct Skid {
    id: u32,
    source: Vec2,
    at: Vec2,
    dir: Vec2,
    born: f32,
    seed: f32,
    power: f32,
    surface: Ground,
}

#[derive(Clone, Copy, PartialEq)]
enum Ground {
    Earth,
    Deck,
    Water,
}

fn surface(frame: &Frame, p: Vec2) -> (Ground, Vec3) {
    let map = &frame.field.document;
    if let Some(y) = deck_height(map, p.x, p.y) {
        (Ground::Deck, Vec3::new(p.x, y + 0.035, p.y))
    } else if let Some(y) = water_surface(map, p.x, p.y) {
        (Ground::Water, Vec3::new(p.x, y + 0.035, p.y))
    } else {
        (Ground::Earth, on_ground(frame.field, p))
    }
}

fn weight(distance: f32, seed: f32) -> (f32, f32) {
    let lag = distance.min(4.) * 0.041 + seed * 0.026;
    let force = (1. - distance * 0.119).clamp(0., 1.) * (0.84 + 0.16 * seed);
    (lag, force)
}

impl Brakes {
    pub(super) fn clear(&mut self) {
        self.0.clear();
    }

    pub(super) fn check(&mut self, frame: &Frame, group: i32, origin: Vec2, dir: Vec2, born: f32) {
        if frame.reduced || frame.now - born > 0.22 {
            return;
        }
        for unit in &frame.view.entities {
            if unit.regiment_id != Some(group) || unit.hp_permille <= 0 || unit.death_tick.is_some()
            {
                continue;
            }
            if self.0.len() == LIMIT {
                break;
            }
            let p = Vec2::new(unit.x as f32, unit.y as f32) * 0.001;
            let dist = p.distance(origin);
            if dist > 5.75
                || !frame.visible(p)
                || self
                    .0
                    .iter()
                    .any(|s| s.id == unit.id && born - s.born < 0.55)
            {
                continue;
            }
            let seed = (unit.id.wrapping_mul(0x9e37_79b9) >> 16) as f32 / 65536.;
            let at = p + dir * (0.30 + seed * 0.12);
            if !frame.visible(at) {
                continue;
            }
            let (surface, foot) = surface(frame, at);
            if !frame.in_shot(foot, 1.75) {
                continue;
            }
            let (lag, power) = weight(dist, seed);
            self.0.push(Skid {
                id: unit.id,
                source: origin,
                at,
                dir,
                born: born + lag,
                seed,
                power,
                surface,
            });
        }
    }

    pub(super) fn draw(&mut self, frame: &Frame, dust: &mut Vec<Dust>, metal: &mut Filings) {
        if frame.reduced {
            self.clear();
            return;
        }
        self.0.retain(|s| {
            let age = frame.now - s.born;
            if age >= LIFE
                || !frame.visible(s.at)
                || !frame.visible(s.source)
                || !frame.in_shot(on_ground(frame.field, s.at), 2.)
            {
                return false;
            }
            if age >= 0. {
                s.roll(frame, age, dust);
                s.turf(frame, age, metal);
            }
            true
        });
    }
}

impl Skid {
    // Two different clocks: dark sod peels off at speed; the fine edge
    // lingers in the sun, drifting in the same breeze as the hoof trails.
    fn roll(&self, frame: &Frame, age: f32, dust: &mut Vec<Dust>) {
        let water = self.surface == Ground::Water;
        for i in 0..6 {
            let (s, c) = (self.seed * std::f32::consts::TAU + i as f32 * 2.4).sin_cos();
            let coarse = i < 2;
            let delay = if coarse { 0. } else { 0.068 + 0.068 * s };
            let life = if water {
                0.47
            } else if coarse {
                0.43
            } else {
                1.42 + 0.24 * c
            };
            let u = (age - delay) / life;
            if !(0.0..1.).contains(&u) {
                continue;
            }
            let stride = (1. - (1. - u).powi(4)) * (0.63 + 0.37 * self.power);
            let lateral = self.dir.perp() * (0.076 + stride * 0.54) * s;
            let cast = self.dir * (0.55 + 0.44 * c) * stride;
            let drift = if water || coarse {
                Vec2::ZERO
            } else {
                Vec2::new(0.22, 0.165) * age
            };
            let p = self.at + cast + lateral + drift;
            if !frame.visible(p) {
                continue;
            }
            let (ground, mut at) = surface(frame, p);
            if self.surface != ground {
                continue;
            }
            let (grain, size, rise, density) = match ground {
                Ground::Water => (Grain::Water, 0.51, 1.98 * u * (1. - u), 0.83),
                Ground::Deck => (Grain::Stone, 0.65, 0.31 * stride, 0.43),
                Ground::Earth if coarse => (Grain::Loam, 0.46, 0.98 * u * (1. - u), 0.86),
                Ground::Earth => (Grain::Silt, 1., (0.43 + 0.13 * s) * stride + 0.21 * u, 0.64),
            };
            at.y += rise + 0.035;
            let width = (0.12 + 0.82 * u.sqrt()) * size * (1. + 0.21 * s);
            let opacity = density * self.power * (u * 10.).min(1.) * (1. - u).powi(2);
            dust.push(Dust {
                at,
                grain,
                width,
                height: width * (0.62 + 0.13 * c),
                opacity,
            });
        }
    }

    // Small chips follow ballistic paths, then disappear into the actual
    // slope. Dirt is not hot metal; reserve the glint for the reported stop.
    fn turf(&self, frame: &Frame, age: f32, metal: &mut Filings) {
        if age > 0.53 || self.surface == Ground::Deck {
            return;
        }
        let (_, start) = surface(frame, self.at);
        let splash = self.surface == Ground::Water;
        for i in 0..9 {
            let turn = self.seed * 47.02 + i as f32 * 2.4;
            let (s, c) = turn.sin_cos();
            let t = age - 0.033 * (1. + s);
            let v = (3.41 + 1.4 * (turn * 2.8).sin()) * self.power.sqrt();
            if t <= 0. || v < 9.8 * t {
                continue;
            }
            let speed = self.dir * (1.83 + 1.16 * c) + self.dir.perp() * (1.32 * s);
            let p = self.at + speed * (t * self.power);
            if !frame.visible(p) {
                continue;
            }
            let (ground, base) = surface(frame, p);
            let y = start.y + 0.04 + t * (v - 9.8 * t);
            if ground != self.surface || y < base.y {
                continue;
            }
            let pos = Vec3::new(p.x, y, p.y);
            let span = (0.019 + 0.014 * c.abs()) * (1. - 0.83 * t) * self.power.sqrt();
            let axis = Vec3::new(speed.x * 0.44, (turn + t * 30.).cos(), speed.y * 0.44) * span;
            let (base, rim) = if splash {
                (
                    Vec4::new(0.19, 0.33, 0.37, 0.28),
                    Vec4::new(1.31, 1.48, 1.57, 0.81),
                )
            } else {
                (
                    Vec4::new(0.032, 0.019, 0.012, 0.91),
                    Vec4::new(0.42, 0.28, 0.092, 0.83),
                )
            };
            metal.ribbon(
                frame,
                pos - axis,
                pos + axis,
                Vec2::new(span * 0.62, span * 0.13),
                base,
                rim,
            );
        }
    }
}

#[test]
fn cavalry_closes_from_contact_outward_without_a_second_blow() {
    for seed in [0., 0.4, 1.] {
        let (a, k) = weight(0., seed);
        let (b, m) = weight(2.1, seed);
        let (c, n) = weight(5.2, seed);
        assert!(a < 0.03 && a < b && b < c && c < 0.20);
        assert!(k > m && m > n && n > 0.);
    }
}
