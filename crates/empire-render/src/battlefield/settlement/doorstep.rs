//! The last two metres between a doorstep and a lane. Survey only the
//! immutable terrain here: yard ink can be cached independently of other
//! plots, and an unseen building cannot change the outline of a path.
use super::{Lot, MapDocument, Paving, is_water};
use bevy::prelude::{Vec2, Vec4};
use empire_contracts::map::TerrainType;

#[derive(Clone, Copy)]
pub(super) struct Landing {
    origin: Vec2,
    across: Vec2,
    reach: f32,
    turn: f32,
    dressed: f32,
}

// A fan worn by feet, not a wagon-width extension of the house's collision box.
// Stop on the first bank or cliff, even if the next tile is road again.
fn approach(sample: impl Fn(Vec2) -> Option<(TerrainType, i32)>, bias: f32) -> (f32, f32) {
    let mut best = (1.13_f32, bias * 0.24);
    let mut cost = f32::INFINITY;
    for side in [0., -0.54, 0.54] {
        let mut height: Option<i32> = None;
        for step in 0..=8 {
            let run = step as f32 * 0.25;
            let delta = Vec2::new(side * run, run - 0.04);
            let Some((tile, h)) = sample(delta) else {
                break;
            };
            if is_water(tile) || height.is_some_and(|v| v.abs_diff(h) > 1) {
                if side == 0. {
                    best.0 = best.0.min(run);
                }
                break;
            }
            height = Some(h);
            if tile == TerrainType::Dirt && step > 0 {
                let score = run + side.abs() * 0.79;
                if score < cost {
                    cost = score;
                    best = ((run + 0.64).min(2.18), side * run);
                }
                break;
            }
        }
    }
    best
}

impl Landing {
    pub(super) fn survey(map: &MapDocument, lot: Lot) -> Option<Self> {
        if !lot.complete || lot.plot.role != "house" {
            return None;
        }
        let origin = lot.door() - lot.front * 0.26;
        let across = lot.front.perp();
        let sample = |q: Vec2| {
            let p = origin + q.x * across + q.y * lot.front;
            if p.min_element() < 0. || p.x >= map.width as f32 || p.y >= map.height as f32 {
                return None;
            }
            let i = p.y as usize * map.width as usize + p.x as usize;
            Some((map.terrain[i], map.elevation[i]))
        };
        let bias = (origin.x * 2.34 - origin.y * 1.73).sin();
        let (reach, turn) = approach(sample, bias);
        let dressed = match lot.plot.paving {
            Paving::Caravan => 0.,
            Paving::Sand | Paving::Shore => 0.44,
            Paving::Forum | Paving::Terrace => 0.93,
            Paving::Lane => 0.82,
            _ => 0.66,
        };
        Some(Self {
            origin,
            across,
            reach,
            turn,
            dressed,
        })
    }

    pub(super) fn ink(self, p: Vec2, out: f32, skirt: f32, contact: f32) -> Vec4 {
        let mut colour = Vec4::new(skirt * 0.39, 0., contact * contact, 0.);
        if out < -0.35 || out >= self.reach {
            return colour;
        }
        let along = out.max(0.) / self.reach.max(0.01);
        let bend = along * along * (3. - 2. * along);
        let x = (p - self.origin).dot(self.across) - self.turn * bend;
        let flare = 0.34 + 0.30 * along;
        let distance = x.abs() / flare;
        let end = (1. - along * along).min(1. + out * 2.85);
        let tread = (1.26 - distance * 0.76).max(0.) * end;
        // A few exposed noses of stone near the door, then dust all the
        // way out to the road. The A channel belongs to cart wheels.
        colour.x = colour.x.max(tread);
        colour.y = self.dressed * (1.12 - out.max(0.) * 1.38 - distance * 0.41).max(0.) * end;
        colour
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use TerrainType::{Dirt, Grass, ShallowWater};

    #[test]
    fn follow_the_open_shoulder_but_do_not_cross_a_bank() {
        let side = |p: Vec2| Some((if p.x < -0.42 { Dirt } else { Grass }, 0));
        let (reach, turn) = approach(side, 0.);
        assert!(turn < -0.4 && reach > 1.5);
        for obstruction in [(ShallowWater, 0), (Grass, 2)] {
            let cut = |p: Vec2| {
                Some(if p.y < 0.32 {
                    (Grass, 0)
                } else if p.y < 0.67 {
                    obstruction
                } else {
                    (Dirt, 0)
                })
            };
            let (reach, _) = approach(cut, 0.);
            assert!(reach <= 0.5);
        }
    }

    #[test]
    fn no_wheels_or_stone_bleed_beyond_a_threshold() {
        let path = Landing {
            origin: Vec2::ZERO,
            across: Vec2::X,
            reach: 1.9,
            turn: 0.6,
            dressed: 0.9,
        };
        let at = |x, y| path.ink(Vec2::new(x, y), y, 0., 0.);
        assert!(at(0., 0.).y > 0.8);
        assert!(at(0.3, 1.).x > at(-0.3, 1.).x);
        assert_eq!(at(0.3, 1.).y, 0.);
        assert_eq!(at(0.3, 1.).w, 0.);
        assert_eq!(at(0.6, 1.9), Vec4::ZERO);
        assert_eq!(at(0., -0.4), Vec4::ZERO);
    }
}
