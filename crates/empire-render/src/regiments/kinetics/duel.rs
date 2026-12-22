//! A short blade advancing at full reach puts its owner's chest well
//! ahead of the feet. Share that loss of space between two *visible* poses.
//! No inferred enemy target, cooldown, hit, animation restart or root motion.
use super::rise;
use bevy::prelude::*;
use std::collections::HashMap;

pub(super) enum Contact {
    Own {
        id: u32,
        target: u32,
        blade: bool,
        tip_set: f32,
        at: f32,
    },
    Counter {
        id: u32,
        blade: bool,
        at: f32,
    },
}

pub(super) struct Pose {
    pub root: Entity,
    pub drive: Vec3,
    pub committed: f32,
}

struct Reach {
    id: u32,
    source: usize,
    target: u32,
    blade: bool,
    tip_set: f32,
    at: f32,
}

struct Demand {
    pose: Pose,
    fold: f32,
}

#[derive(Default)]
pub(super) struct Floor {
    poses: Vec<Demand>,
    attacks: Vec<Reach>,
    guards: HashMap<u32, (usize, bool, f32)>,
}

// The waist and upper torso move together only through the forward key.
// A raised weapon or an idle stance does not displace the opponent.
fn advance(t: f32) -> f32 {
    rise(t, 0.408, 0.545) - rise(t, 0.64, 0.894)
}

fn aligned(a: &GlobalTransform, b: &GlobalTransform) -> f32 {
    let line = b.translation() - a.translation();
    let d = line.xz().length();
    if !(0.54..=0.90).contains(&d) {
        return 0.;
    }
    let aim = line.xz() / d;
    let front = |pose: &GlobalTransform| pose.affine().matrix3.z_axis.xz().normalize_or_zero();
    let facing = front(a).dot(aim).min(-front(b).dot(aim));
    // Do not redirect a flank attack, a strike across a terrace or an
    // opponent who has simply turned away. Fade over the shoulder angle.
    rise(facing, 0.965, 0.995) * (1. - rise(line.y.abs(), 0.065, 0.15))
}

// The long weapon clears the front twice: a deep wind-up, then a
// shallower recovery. Keep the intervening thrust free of corrections.
fn pike_open(t: f32) -> bool {
    (0.095..0.565).contains(&t) || (0.735..1.).contains(&t)
}

// The guard is drawing back a long weapon. Step into the available
// space with the cutting shoulder, without dragging the guard forward.
// Work in the attacker's local axes; turning either side-on disables
// the correction in aligned(). Only unbend an already flexed knee.
fn follow_opening(
    drive: &mut Vec3,
    source: &GlobalTransform,
    target: &GlobalTransform,
    distance: f32,
    weight: f32,
    phase: f32,
) -> f32 {
    let offset = target.translation() - source.translation();
    let right = source.affine().matrix3.x_axis.xz().normalize_or_zero();
    let turn = right.dot(offset.xz() / distance);
    let close = rise(phase, 0.45, 0.565);
    let check = rise(distance, 0.60, 0.68) * (rise(phase, 0.15, 0.28) - close);
    // Only take the earlier step or follow the recovery when the
    // cutting shoulder is square to the guard on nearly level ground.
    let square = (1. - rise(turn.abs(), 0.085, 0.185)) * (1. - rise(offset.y.abs(), 0., 0.09));
    let recover = rise(phase, 0.735, 0.89) - rise(phase, 0.93, 1.);
    let follow =
        rise(distance, 0.565, 0.661) * (rise(phase, 0.095, 0.245) - close + 0.64 * recover);
    let opening = check + (follow - check) * square;
    let step = weight * opening;
    drive.x += (turn * 0.75 - 0.055).clamp(-0.12, 0.12) * step;
    drive.y -= (0.036 * rise(offset.y, 0.01, 0.09) * step).min(drive.y.max(0.));
    -0.22 * opening
}

impl Floor {
    pub fn add(&mut self, pose: Pose, contact: Contact) {
        let i = self.poses.len();
        match contact {
            Contact::Own {
                id,
                target,
                blade,
                tip_set,
                at,
            } => {
                self.attacks.push(Reach {
                    id,
                    source: i,
                    target,
                    blade,
                    tip_set,
                    at,
                });
            }
            Contact::Counter { id, blade, at } => {
                self.guards.insert(id, (i, blade, at));
            }
        }
        self.poses.push(Demand { pose, fold: 0. });
    }

    /// Resolve *before* the existing weight transfer and recoil filter.
    /// Simultaneous demands on one guard overlap; they never add up.
    pub fn arrange(
        &mut self,
        tick: u32,
        geometry: impl Fn(Entity) -> Option<GlobalTransform>,
    ) -> impl Iterator<Item = Pose> {
        for reach in self.attacks.drain(..) {
            let Some(&(other, blade, opposing)) = self.guards.get(&reach.target) else {
                continue;
            };
            let pressure = if blade || (!reach.blade && reach.tip_set > 0.) {
                advance(opposing)
            } else if reach.blade && pike_open(opposing) {
                // The opening depends on the bearing as well as the clock.
                1.
            } else {
                continue;
            };
            let overlap = advance(reach.at) * pressure;
            if overlap <= 0. {
                continue;
            }
            let Some(a) = geometry(self.poses[reach.source].pose.root) else {
                continue;
            };
            let Some(b) = geometry(self.poses[other].pose.root) else {
                continue;
            };
            let weight = aligned(&a, &b) * overlap;
            if weight <= 0. {
                continue;
            }
            // A cut advances the chest by ~0.30 tile, a thrust by ~0.10.
            // The lancer has already drawn back at close range. Ask the
            // closing swordsman to check more of his forward body weight.
            let d = a.translation().xz().distance(b.translation().xz());
            // A forward-set point can run past the far shoulder when both
            // torsos advance together. Let the guard check half the set.
            // At the end of the weapon's reach the full step is needed.
            let check = 0.5 * reach.tip_set * (1. - rise(d, 0.70, 0.79));
            let (own, counter) = match (reach.blade, blade) {
                (true, false) => (
                    follow_opening(
                        &mut self.poses[reach.source].pose.drive,
                        &a,
                        &b,
                        d,
                        weight,
                        opposing,
                    ),
                    0.,
                ),
                (true, true) => (0.22, 0.22),
                (false, true) => (0.155, 0.335 + check),
                (false, false) => (0., check),
            };
            self.poses[reach.source].fold = own * weight;
            let guard = &mut self.poses[other];
            guard.fold = guard.fold.max(counter * weight);
            trace!(target: "empire_client::render::spacing", tick, actor = reach.id, blade = reach.blade, phase = reach.at, opposing, weight, fold = own * weight, "closing poses");
        }
        self.guards.clear();
        self.poses.drain(..).map(|mut item| {
            if item.fold != 0. {
                item.pose.drive.z = (item.pose.drive.z - item.fold).clamp(-0.35, 0.62);
            }
            item.pose
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn facing(at: Vec3, radians: f32) -> GlobalTransform {
        GlobalTransform::from(
            Transform::from_translation(at).with_rotation(Quat::from_rotation_y(radians)),
        )
    }

    #[test]
    fn a_flank_or_a_fleeing_target_has_no_counterpressure() {
        let first = GlobalTransform::IDENTITY;
        let position = 0.60 * Vec3::Z;
        let head_on = std::f32::consts::PI;
        assert_eq!(aligned(&first, &facing(position, head_on)), 1.);
        for (p, rotation) in [
            (position, head_on / 2.),
            (position, 0.),
            (position + Vec3::Y * 0.23, head_on),
            (Vec3::Z, head_on),
            (Vec3::ZERO, head_on),
        ] {
            assert_eq!(aligned(&first, &facing(p, rotation)), 0.);
        }
        for phase in [0., 0.32, 0.40, 0.91, 1.] {
            assert_eq!(advance(phase), 0.);
        }
    }

    #[test]
    fn a_long_guard_opens_twice_but_not_through_the_forward_thrust() {
        let mut floor = Floor::default();
        let swing = |n| Pose {
            root: Entity::from_raw_u32(n).unwrap(),
            drive: Vec3::Z * 0.325,
            committed: 1.,
        };
        for (d, at, blade, drive, expected) in [
            (0.78, 0.34, true, 0.325, 0.545),
            (0.78, 0.34, true, 0.484, 0.62),
            (0.56, 0.34, true, 0.484, 0.484),
            (0.60, 0.34, true, 0.484, 0.5504051),
            (0.78, 0.92, true, 0.325, 0.4658),
            (0.78, 1., true, 0.325, 0.325),
            (0.78, 0.34, false, 0.484, 0.484),
            (0.78, 0.57, true, 0.484, 0.484),
        ] {
            let mut attacker = swing(1);
            attacker.drive.z = drive;
            floor.add(
                attacker,
                Contact::Own {
                    id: 3,
                    target: 7,
                    tip_set: 0.,
                    blade,
                    at: 0.56,
                },
            );
            floor.add(
                swing(2),
                Contact::Counter {
                    id: 7,
                    blade: false,
                    at,
                },
            );
            let mut poses = floor.arrange(81, |id| {
                Some(if id == swing(2).root {
                    facing(Vec3::Z * d, std::f32::consts::PI)
                } else {
                    GlobalTransform::IDENTITY
                })
            });
            assert!((poses.next().unwrap().drive.z - expected).abs() < 1e-5);
            assert_eq!(poses.next().unwrap().drive, swing(2).drive);
        }
    }

    #[test]
    fn blade_recentres_in_local_space_without_stretching_or_lifting_the_guard() {
        let origin = facing(Vec3::ZERO, std::f32::consts::FRAC_PI_2);
        for (yaw, expected) in [
            (-0.12_f32, -0.12),
            (0., -0.055),
            (0.12, 0.12_f32.sin() * 0.75 - 0.055),
        ] {
            let aim = Vec3::new(yaw.cos(), 0., -yaw.sin()) * 0.72;
            let mut drive = Vec3::Y * 0.014;
            let guard = facing(aim + Vec3::Y * 0.10, 0.);
            let transfer = follow_opening(&mut drive, &origin, &guard, 0.72, 1., 0.34);
            assert!((drive.x - expected).abs() < 1e-5);
            assert_eq!(drive.y, 0.);
            assert_eq!(transfer, -0.22);
        }
        let mut drive = Vec3::new(0.03, -0.05, 0.48);
        let guard = facing(Vec3::X * 0.72 + Vec3::Y * 0.1, 0.);
        follow_opening(&mut drive, &origin, &guard, 0.72, 0.5, 0.34);
        assert_eq!(drive.y, -0.05);
    }

    #[test]
    fn the_recovery_step_fades_before_a_flank_or_a_ledge() {
        let from = GlobalTransform::IDENTITY;
        let mut drive = Vec3::ZERO;
        for at in [Vec3::new(0.16, 0., 0.7), Vec3::new(0., 0.1, 0.72)] {
            let guard = facing(at, std::f32::consts::PI);
            let range = at.xz().length();
            let weight = aligned(&from, &guard);
            assert!(weight > 0. && pike_open(0.91));
            assert_eq!(
                follow_opening(&mut drive, &from, &guard, range, weight, 0.91),
                0.
            );
            assert_eq!(drive, Vec3::ZERO);
        }
        for t in [0., 0.09, 0.57, 0.66, 0.735 - 0.001, 1.] {
            assert!(!pike_open(t));
        }
    }

    #[test]
    fn a_forward_point_checks_only_the_opposing_advance_at_close_range() {
        let mut floor = Floor::default();
        let swing = |n| Pose {
            root: Entity::from_raw_u32(n).unwrap(),
            drive: Vec3::Z * 0.10,
            committed: 1.,
        };
        for (d, at, tip_set, check) in [
            (0.70, 0.60, 0.07, 0.035),
            (0.81, 0.60, 0.07, 0.),
            (0.70, 0.31, 0.07, 0.),
            (0.70, 0.60, 0., 0.),
        ] {
            floor.add(
                swing(1),
                Contact::Own {
                    id: 3,
                    target: 7,
                    blade: false,
                    tip_set,
                    at: 0.56,
                },
            );
            floor.add(
                swing(2),
                Contact::Counter {
                    id: 7,
                    blade: false,
                    at,
                },
            );
            let mut poses = floor.arrange(22, |id| {
                Some(if id == swing(2).root {
                    facing(Vec3::Z * d, std::f32::consts::PI)
                } else {
                    GlobalTransform::IDENTITY
                })
            });
            assert_eq!(poses.next().unwrap().drive, swing(1).drive);
            assert!((poses.next().unwrap().drive.z - (0.10 - check)).abs() < 1e-5);
        }
    }

    #[test]
    fn demand_is_current_order_independent_shared_and_bounded() {
        let mut floor = Floor::default();
        let make = |id| Pose {
            root: Entity::from_raw_u32(id).unwrap(),
            drive: Vec3::new(0.02, 0.05, if id == 1 { -0.21 } else { 0.325 }),
            committed: 1.,
        };
        let guard = make(3).root;
        let place = |root| {
            Some(if root == guard {
                facing(0.60 * Vec3::Z, std::f32::consts::PI)
            } else {
                GlobalTransform::IDENTITY
            })
        };
        for ids in [[1, 2, 3], [3, 2, 1]] {
            for id in ids {
                let swing = if id == 3 {
                    Contact::Counter {
                        id: 7,
                        blade: true,
                        at: 0.56,
                    }
                } else {
                    Contact::Own {
                        id,
                        target: 7,
                        tip_set: 0.,
                        blade: id == 2,
                        at: 0.56,
                    }
                };
                floor.add(make(id), swing);
            }
            for (pose, id) in floor.arrange(80, place).zip(ids) {
                let expected = match id {
                    1 => -0.35,
                    2 => 0.105,
                    _ => -0.01,
                };
                assert!((pose.drive.z - expected).abs() < 1e-5);
                assert_eq!(pose.drive.xy(), make(id).drive.xy());
            }
        }
        // No reusing last frame's opponent, even with the same public ID.
        floor.add(
            make(2),
            Contact::Own {
                id: 2,
                target: 7,
                tip_set: 0.,
                blade: true,
                at: 0.56,
            },
        );
        assert_eq!(
            floor.arrange(81, place).next().unwrap().drive,
            make(2).drive
        );
        floor.add(
            make(3),
            Contact::Counter {
                id: 7,
                blade: true,
                at: 0.56,
            },
        );
        assert_eq!(
            floor.arrange(82, place).next().unwrap().drive,
            make(3).drive
        );
    }
}
