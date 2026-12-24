//! Visual clearance between a horse and a standing fighter. Unlike a weapon
//! reach check, this applies to a lone duel and to fully baked infantry too.
//! Only visible, living actors enter the grid. Never change an actor root.
use super::{EntityHashMap, rise};
use bevy::prelude::*;
use std::collections::HashMap;

const CELL: f32 = 1.16;
const MAX_STEP: f32 = 0.226;

struct Body {
    root: Entity,
    at: Vec3,
    front: Vec2,
    attacking: bool,
    previous: Option<usize>,
    step: Vec2,
}

// Minkowski sum of the horse's spine and the foot soldier's chest.
// Keep the point and shaft OUT of this volume: they must cross its edge.
// At the saddle, steps go sideways; beyond the muzzle they go fore/aft.
fn separate(front: Vec2, delta: Vec3) -> Vec2 {
    if delta.y.abs() >= 0.35 || delta.xz().length_squared() >= CELL * CELL {
        return Vec2::ZERO;
    }
    let along = front.dot(delta.xz());
    // Use the nose's forward cap even when a deep frontal lunge has
    // already carried the opponent past the end of the neck. Otherwise
    // an infinitesimal turn can flip the normal from left to right.
    let lateral = front.perp_dot(delta.xz()).abs();
    let frontal = rise(along, 0.26, 0.55) * (1. - rise(lateral, 0.06, 0.31));
    let cap = front * (1.095 - along).clamp(0., 0.45);
    let spine = front * along.clamp(-0.27, 0.665);
    let gap = delta.xz() - spine;
    let length = gap.length();
    let depth = 0.43 - length;
    let outward = if length > 0.001 {
        gap / length
    } else {
        front.perp()
    };
    (outward * depth.max(0.)).lerp(cap, frontal) * (1. - rise(delta.y.abs(), 0.12, 0.35))
}

// At their simultaneous contact key the measured forward extents
// are 0.871 (muzzle) + 0.306 (levy brow). Check the infantry lunge
// at the sole rather than dragging the feet apart or bending a weapon.
pub(super) fn check_step(base: &GlobalTransform, shift: Vec2, phase: f32) -> Vec3 {
    let front = base.affine().matrix3.z_axis.xz().normalize_or_zero();
    let weight = rise(-front.dot(shift), 0.025, 0.14);
    let step = rise(phase, 0.24, 0.46) - rise(phase, 0.64, 0.86);
    -Vec3::Z * (0.19 * weight * step)
}

#[derive(Default)]
pub(super) struct Clearance {
    heads: HashMap<IVec2, usize>,
    feet: Vec<Body>,
    mounts: Vec<Body>,
    settled: EntityHashMap<(Vec2, bool, Vec2)>,
    sampled: Option<u32>,
}

impl Clearance {
    pub fn reset(&mut self) {
        self.settled.clear();
        self.sampled = None;
    }

    pub fn begin(&mut self) {
        self.heads.clear();
        self.feet.clear();
        self.mounts.clear();
    }

    pub fn add(&mut self, root: Entity, base: &GlobalTransform, riding: bool, attacking: bool) {
        let mut body = Body {
            root,
            at: base.translation(),
            attacking,
            front: base.affine().matrix3.z_axis.xz().normalize_or_zero(),
            previous: None,
            step: Vec2::ZERO,
        };
        if riding {
            self.mounts.push(body);
        } else {
            body.previous = self
                .heads
                .insert((body.at.xz() / CELL).floor().as_ivec2(), self.feet.len());
            self.feet.push(body);
        }
    }

    pub fn resolve(&mut self, dt: f32, tick: u32, mut place: impl FnMut(Entity, Vec2)) {
        let mut pairs = 0;
        let mut worst = 0_f32;
        for horse in &mut self.mounts {
            let center = (horse.at.xz() / CELL).floor().as_ivec2();
            for x in -1..=1 {
                for y in -1..=1 {
                    let mut next = self.heads.get(&(center + IVec2::new(x, y))).copied();
                    while let Some(i) = next {
                        let soldier = &mut self.feet[i];
                        next = soldier.previous;
                        if !horse.attacking && !soldier.attacking {
                            continue;
                        }
                        let push = separate(horse.front, soldier.at - horse.at);
                        if push != Vec2::ZERO {
                            horse.step -= 0.48 * push;
                            soldier.step += 0.52 * push;
                            worst = worst.max(push.length());
                            pairs += 1;
                        }
                    }
                }
            }
        }
        if self.sampled != Some(tick) && tick.is_multiple_of(10) {
            self.sampled = Some(tick);
            trace!(target: "empire_client::render::clearance", tick, pairs, worst,
                attacks = self.mounts.iter().chain(&self.feet).filter(|b| b.attacking).count(),
                "visible melee");
        }
        let enter = 1. - (-dt * 32.).exp();
        let exit = 1. - (-dt * 10.).exp();
        for b in self.mounts.iter().chain(&self.feet) {
            if b.step == Vec2::ZERO {
                continue;
            }
            let (step, touched, target) = self.settled.entry(b.root).or_default();
            *touched = true;
            // A planted saddle should not follow every small change to a
            // neighbour's yaw. Dead band in tile space, not per-frame speed.
            let goal = b.step.clamp_length_max(MAX_STEP);
            if goal.distance_squared(*target) > 0.006 * 0.006 {
                *target = goal;
            }
            *step += ((*target - *step) * enter).clamp_length_max(1.35 * dt);
        }
        // Decay even when the last attack ends. Removing the root from
        // the visible set must never keep a displaced corpse or silhouette.
        self.settled.retain(|&id, (step, touched, target)| {
            if !std::mem::take(touched) {
                *target = Vec2::ZERO;
                *step *= 1. - exit;
            }
            place(id, *step);
            step.length_squared() > 1e-7
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn duel_shares_space_without_drift_and_resets() {
        let mut field = Clearance::default();
        let draw = |field: &mut Clearance, dt| {
            let mut distance = 0.79;
            field.resolve(dt, 40, |id, delta| {
                assert!(delta.length() <= MAX_STEP + 1e-6);
                distance += if id == Entity::from_bits(1) {
                    -delta.y
                } else {
                    delta.y
                };
            });
            distance
        };
        let add = |field: &mut Clearance, fighting| {
            field.begin();
            field.add(
                Entity::from_bits(1),
                &GlobalTransform::IDENTITY,
                true,
                fighting,
            );
            field.add(
                Entity::from_bits(2),
                &GlobalTransform::from_xyz(0., 0., 0.79),
                false,
                false,
            );
        };
        add(&mut field, false);
        assert_eq!(draw(&mut field, 0.03), 0.79);
        for _ in 0..60 {
            add(&mut field, true);
            draw(&mut field, 1. / 60.);
        }
        let contact = draw(&mut field, 0.);
        assert!((contact - 1.095).abs() < 0.001);
        field.begin();
        assert_eq!(draw(&mut field, 0.), contact);
        assert!(draw(&mut field, 0.2) < 0.84);
        field.reset();
        assert_eq!(draw(&mut field, 0.1), 0.79);
    }

    #[test]
    fn counterstep_keeps_the_foot_planted_and_clears_both_heads() {
        let lean = |shift, phase| check_step(&GlobalTransform::IDENTITY, shift, phase);
        let pose = super::super::planted(lean(-Vec2::Y * 0.16, 0.56));
        let foot = Vec3::new(0.07, 0., 0.2);
        assert_eq!(pose.transform_point(foot), foot);
        assert!(pose.transform_point(Vec3::new(0., 0.76, 0.306)).z + 0.871 < 1.095);
        assert_eq!(lean(Vec2::X * 0.2, 0.55), Vec3::ZERO);
        assert_eq!(lean(-Vec2::Y * 0.2, 1.), Vec3::ZERO);
    }

    #[test]
    fn packed_line_bounds_overlapping_fronts() {
        let mut field = Clearance::default();
        field.add(Entity::from_bits(1), &GlobalTransform::IDENTITY, true, true);
        for i in 2..10 {
            let x = (i as f32 - 5.5) * 0.03;
            field.add(
                Entity::from_bits(i),
                &GlobalTransform::from_xyz(x, 0., 0.58),
                false,
                false,
            );
        }
        let mut count = 0;
        field.resolve(0.3, 10, |id, delta| {
            assert!(delta.length() <= MAX_STEP + 1e-6);
            if id == Entity::from_bits(1) {
                assert!(delta.y < -0.21);
            }
            count += 1;
        });
        assert_eq!(count, 9);
    }

    #[test]
    fn nose_and_flank_have_different_clearance() {
        let front = Vec2::Y;
        assert!(separate(front, Vec3::Z * 0.62).y > 0.35);
        assert_eq!(separate(front, Vec3::X * 0.62), Vec2::ZERO);
        assert_eq!(separate(front, Vec3::Z * -0.75), Vec2::ZERO);
        assert_eq!(separate(front, Vec3::Y * 0.36), Vec2::ZERO);
        assert!(separate(Vec2::X, Vec3::X * 0.62).x > 0.35);
    }
}
