//! Visual clearance between mounts and nearby fighters. Unlike a weapon
//! reach check, this applies to a lone duel and to fully baked infantry too.
//! Only visible, living actors enter the grid. Never change an actor root.
use super::{EntityHashMap, rise};
use bevy::platform::collections::HashMap;
use bevy::prelude::*;
mod compression;

const CELL: f32 = 1.16;
const MAX_STEP: f32 = 0.226;

struct Body {
    root: Entity,
    at: Vec3,
    front: Vec2,
    attacking: bool,
    previous: Option<usize>,
    step: Vec2,
    pass: Vec2,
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

// Two opposing mounts must pass shoulder to shoulder. Backing both up
// until their noses clear would put a sword out of reach. Use the common
// heading, not either horse's yaw in isolation. This gives equal and
// opposite corrections even when the query visits them in reverse order.
const PASS_RANGE: f32 = 1.72;

fn passing_lane(a: &Body, b: &Body, previous: &EntityHashMap<(Vec2, bool, Vec2)>) -> Vec2 {
    if !(a.attacking || b.attacking) || a.front.dot(b.front) > -0.55 {
        return Vec2::ZERO;
    }
    let gap = b.at - a.at;
    if gap.y.abs() >= 0.35 || gap.xz().length_squared() >= PASS_RANGE * PASS_RANGE {
        return Vec2::ZERO;
    }
    let line = (a.front - b.front).normalize();
    let along = line.dot(gap.xz());
    let across = line.perp();
    let lane = across.dot(gap.xz());
    if along <= 0.22 || lane.abs() >= 0.43 {
        return Vec2::ZERO;
    }
    // Stay on the chosen rein through small oscillations in the headings.
    // In an exact tie present the sword arm rather than the rein hand.
    let side = if lane.abs() < 0.058 {
        let prior = |body: &Body| previous.get(&body.root).map_or(Vec2::ZERO, |s| s.0);
        if across.dot(prior(b) - prior(a)) < -0.018 {
            -1.
        } else {
            1.
        }
    } else {
        lane.signum()
    };
    let weight = rise(along, 0.22, 0.52)
        * (1. - rise(along, 1.20, PASS_RANGE))
        * (1. - rise(gap.y.abs(), 0.12, 0.35))
        * rise(-a.front.dot(b.front), 0.55, 0.91);
    let room = ((0.43 - side * lane) * 0.5).min(0.215);
    (across * side + line * 0.26) * (room * weight)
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
        self.feet.clear();
        self.mounts.clear();
    }

    pub fn add(&mut self, root: Entity, base: &GlobalTransform, riding: bool, attacking: bool) {
        let body = Body {
            root,
            at: base.translation(),
            attacking,
            front: if riding {
                base.affine().matrix3.z_axis.xz().normalize_or_zero()
            } else {
                Vec2::ZERO
            },
            previous: None,
            step: Vec2::ZERO,
            pass: Vec2::ZERO,
        };
        if riding {
            self.mounts.push(body);
        } else {
            self.feet.push(body);
        }
    }

    // Reuse the foot grid after horse/foot contacts. Each pair gets one
    // visit; a line of riders yields to the nearest obstruction instead
    // of summing every lateral demand into a sideways drift.
    fn pass_mounts(&mut self) -> usize {
        if self.mounts.len() < 2 || !self.mounts.iter().any(|m| m.attacking) {
            return 0;
        }
        self.heads.clear();
        let mut pairs = 0;
        for i in 0..self.mounts.len() {
            let (seen, tail) = self.mounts.split_at_mut(i);
            let a = &mut tail[0];
            let cell = (a.at.xz() / PASS_RANGE).floor().as_ivec2();
            for x in -1..=1 {
                for y in -1..=1 {
                    let mut next = self.heads.get(&(cell + IVec2::new(x, y))).copied();
                    while let Some(j) = next {
                        let b = &mut seen[j];
                        next = b.previous;
                        let push = passing_lane(a, b, &self.settled);
                        if push == Vec2::ZERO {
                            continue;
                        }
                        if push.length_squared() > a.pass.length_squared() {
                            a.pass = -push;
                        }
                        if push.length_squared() > b.pass.length_squared() {
                            b.pass = push;
                        }
                        pairs += 1;
                    }
                }
            }
            a.previous = self.heads.insert(cell, i);
        }
        pairs
    }

    pub fn resolve(&mut self, dt: f32, tick: u32, mut place: impl FnMut(Entity, Vec2)) {
        // Clear at build time, not collection time: a second solve of the
        // same frame must not link a foot to itself or a prior mount cell.
        self.heads.clear();
        let mut pairs = 0;
        let mut worst = 0_f32;
        // Foot-only fights have no clearance pairs. Still run the decay
        // below when the last horse disappears behind the fog.
        if !self.mounts.is_empty() {
            for (i, foot) in self.feet.iter_mut().enumerate() {
                foot.previous = self
                    .heads
                    .insert((foot.at.xz() / CELL).floor().as_ivec2(), i);
            }
        }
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
                            // The rider checks less than the file does. At
                            // deep overlap take back the remaining distance
                            // instead of asking a boot to slide indefinitely.
                            let depth = push.length();
                            let step = (push * 0.65).clamp_length_max(MAX_STEP);
                            horse.step -= push - step;
                            soldier.step += step;
                            worst = worst.max(depth);
                            pairs += 1;
                        }
                    }
                }
            }
        }
        if pairs > 0 {
            self.compress();
        }
        let passes = self.pass_mounts();
        if self.sampled != Some(tick) && tick.is_multiple_of(10) {
            self.sampled = Some(tick);
            trace!(target: "empire_client::render::clearance", tick, pairs, passes, worst,
                attacks = self.mounts.iter().chain(&self.feet).filter(|b| b.attacking).count(),
                "visible melee");
        }
        let enter = 1. - (-dt * 32.).exp();
        let exit = 1. - (-dt * 10.).exp();
        for b in self.mounts.iter().chain(&self.feet) {
            let request = b.step + b.pass;
            if request == Vec2::ZERO {
                continue;
            }
            let (step, touched, target) = self.settled.entry(b.root).or_default();
            *touched = true;
            // A planted saddle should not follow every small change to a
            // neighbour's yaw. Dead band in tile space, not per-frame speed.
            let goal = request.clamp_length_max(MAX_STEP);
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
    fn infantry_only_frames_skip_the_grid_but_release_a_displaced_soldier() {
        let mut field = Clearance::default();
        let foot = Entity::from_bits(2);
        let at = GlobalTransform::from_xyz(0., 0., 0.70);
        field.add(foot, &at, false, true);
        field.add(
            Entity::from_bits(1),
            &GlobalTransform::IDENTITY,
            true,
            false,
        );
        field.resolve(0.03, 1, |_, _| {});
        let prior = field.settled[&foot].0.y;
        field.begin();
        field.add(foot, &at, false, true);
        let mut now = 0.;
        field.resolve(0.03, 2, |id, step| {
            if id == foot {
                now = step.y;
            }
        });
        assert!(field.heads.is_empty());
        assert!(now > 0. && now < prior);
    }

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
    fn opposed_riders_keep_one_rein_through_contact() {
        let mut field = Clearance::default();
        let mut steps = [Vec2::ZERO; 2];
        for frame in 0..90 {
            field.begin();
            let poses = [
                GlobalTransform::IDENTITY,
                GlobalTransform::from(
                    Transform::from_xyz(if frame % 2 == 0 { -0.015 } else { 0.015 }, 0., 0.92)
                        .with_rotation(Quat::from_rotation_y(std::f32::consts::PI)),
                ),
            ];
            for i in [frame % 2, 1 - frame % 2] {
                field.add(Entity::from_bits(i as u64 + 1), &poses[i], true, true);
            }
            field.resolve(1. / 60., frame as u32, |id, delta| {
                steps[(id.to_bits() - 1) as usize] = delta;
            });
            assert!(steps[0].abs_diff_eq(-steps[1], 1e-5));
            assert!(steps[0].length() <= MAX_STEP + 1e-5);
            if frame > 15 {
                assert!(steps[0].x > 0.195 && steps[0].y < 0.);
            }
        }
    }

    #[test]
    fn marching_or_offset_riders_do_not_side_step() {
        for (x, height, angle, fighting) in [
            (0., 0., 0., true),
            (0.5, 0., std::f32::consts::PI, true),
            (0., 0.36, std::f32::consts::PI, true),
            (0., 0., std::f32::consts::PI, false),
        ] {
            let mut field = Clearance::default();
            field.add(
                Entity::from_bits(1),
                &GlobalTransform::IDENTITY,
                true,
                fighting,
            );
            let pose =
                Transform::from_xyz(x, height, 0.8).with_rotation(Quat::from_rotation_y(angle));
            field.add(
                Entity::from_bits(2),
                &GlobalTransform::from(pose),
                true,
                fighting,
            );
            field.resolve(0.1, 9, |_, _| panic!("no contact"));
        }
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
