//! A checked line yields into the file behind it only after the first
//! rank has actually given ground. Reuse the visible contact grid. No
//! propagation across gaps, invisible ranks, a ledge or a second file.
use super::{CELL, Clearance, rise};
use bevy::prelude::*;

fn give(step: Vec2, gap: Vec3) -> Vec2 {
    if gap.y.abs() >= 0.18 || gap.xz().length_squared() >= 0.82 * 0.82 {
        return Vec2::ZERO;
    }
    let along = gap.xz().dot(step);
    if along < 0.21 {
        return Vec2::ZERO;
    }
    let narrow = 1. - rise(gap.xz().perp_dot(step).abs(), 0.085, 0.32);
    let level = 1. - rise(gap.y.abs(), 0.055, 0.18);
    step * (narrow * level * rise(along, 0.21, 0.40))
}

impl Clearance {
    pub(super) fn compress(&mut self) {
        for i in 0..self.feet.len() {
            let front = &self.feet[i];
            if front.step.length_squared() < 0.065 * 0.065 {
                continue;
            }
            let Some(&(last, _, _)) = self.settled.get(&front.root) else {
                continue;
            };
            // Only the part of the last step that still supports the
            // current request can transfer. A change of side releases it.
            let dir = front.step.normalize();
            let transfer = last.dot(dir).min(front.step.length());
            if transfer < 0.035 {
                continue;
            }
            let at = front.at;
            let cell = (at.xz() / CELL).floor().as_ivec2();
            for x in -1..=1 {
                for z in -1..=1 {
                    let mut next = self.heads.get(&(cell + IVec2::new(x, z))).copied();
                    while let Some(j) = next {
                        let back = &mut self.feet[j];
                        next = back.previous;
                        if back.step != Vec2::ZERO {
                            continue;
                        }
                        let gap = back.at - at;
                        // Absorb only the lost room, not an existing overlap.
                        let room = (dir.dot(gap.xz()) - 0.566).max(0.);
                        let pressure = ((transfer - room) * 0.63).clamp(0., 0.115);
                        if pressure > 0. {
                            let demand = give(dir, gap) * pressure;
                            if demand.length_squared() > back.pass.length_squared() {
                                back.pass = demand;
                            }
                        }
                    }
                }
            }
        }
    }
}

#[test]
fn the_front_must_move_before_its_neighbour_but_never_pushes_a_third_rank() {
    let mut field = Clearance::default();
    let mut steps = [Vec2::ZERO; 6];
    for frame in 0..20 {
        field.begin();
        for (id, offset) in [
            Vec3::ZERO,
            vec3(0., 0., 0.79),
            vec3(0., 0., 1.36),
            vec3(0., 0., 1.93),
            vec3(0.41, 0., 1.36),
            vec3(0., 0.3, 1.36),
        ]
        .into_iter()
        .enumerate()
        {
            field.add(
                Entity::from_bits(id as u64 + 1),
                &GlobalTransform::from_translation(offset),
                id == 0,
                id == 0,
            );
        }
        field.resolve(1. / 60., frame, |id, v| {
            steps[id.to_bits() as usize - 1] = v
        });
        if frame < 2 {
            assert_eq!(steps[2], Vec2::ZERO);
        }
    }
    assert!(steps[1].y > steps[2].y && steps[2].y > 0.08);
    assert_eq!(steps[3..], [Vec2::ZERO; 3]);
}
