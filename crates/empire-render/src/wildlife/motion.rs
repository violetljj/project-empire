//! Ground contacts are sampled in the group frame. The clock is interpolated
//! simulation time, so a paused photograph stays still even while panning.
use super::{Family, Home, models::Species};
use bevy::prelude::*;
use std::f32::consts::{PI, TAU};

pub(super) struct Pose {
    pub species: Species,
    pub frame: u8,
    pub offset: Vec2,
    pub height: f32,
    pub orientation: Quat,
    pub scale: f32,
}

fn smooth(t: f32) -> f32 {
    let t = t.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

fn face(dir: Vec2) -> Quat {
    Quat::from_rotation_y(dir.x.atan2(dir.y))
}

fn frame(progress: f32) -> u8 {
    (progress.rem_euclid(1.) * 12.) as u8 % 12
}

// The hen takes the shallow side. Each youngster drifts out, stops to
// dabble, then paddles hard to regain the parent's wake. Use the tangent
// of the actual path, including the lateral component, for the bill.
fn swimming(index: u8, t: f32, alarm: f32) -> Vec2 {
    let i = index as f32;
    let elapsed = (alarm - i * 0.085).clamp(0., 6.);
    let fright = if elapsed == 6. {
        0.
    } else {
        TAU * (1. - (1. - elapsed / 6.).powi(3))
    };
    let slow = (t * 0.81 + i * 1.19).sin();
    let wander = (t * 1.33 + i * 3.23).sin();
    let (lag, out) = match index {
        0 => (0., 0.082 + 0.086 * slow),
        1 => (0.84 + 0.114 * slow, -0.058 + 0.092 * wander),
        2 => (1.47 + 0.134 * slow, 0.045 + 0.126 * wander),
        _ => (2.03 + 0.193 * slow, -0.136 + 0.073 * wander),
    };
    let angle = t * 0.48 + 0.143 * (t * 0.83).sin() + fright - lag;
    let (s, c) = angle.sin_cos();
    Vec2::new((0.941 + out) * c, (0.819 + out) * s)
}

fn ducks(index: u8, t: f32, alarm: f32) -> Pose {
    let off = swimming(index, t, alarm);
    let forward =
        swimming(index, t + 0.035, alarm + 0.035) - swimming(index, t - 0.035, alarm - 0.035);
    let i = index as f32;
    let beat = t * (3.16 + 0.27 * i) + i * 2.73;
    let dip = if alarm < 5. {
        0.
    } else {
        smooth(((t * (0.74 + i * 0.087) + i * 2.75).sin() - 0.817) * 5.47)
    };
    let species = match index {
        0 => Species::Drake,
        1 => Species::Hen,
        _ => Species::Duckling,
    };
    Pose {
        species,
        offset: off,
        orientation: face(forward) * Quat::from_rotation_z(0.023 * beat.sin()),
        height: 0.005 + 0.0027 * beat.cos(),
        frame: if dip > 0.001 {
            5 + (dip * 6.).round() as u8
        } else {
            (2. + 2. * (t * 1.67 + i * 2.).sin()).round() as u8
        },
        scale: if index == 3 { 0.882 } else { 1. },
    }
}

fn hare(t: f32, alarm: f32, rotation: Vec2, away: Vec2) -> Pose {
    // Advance only in the air. A motionless ear, then two quick bounds, then
    // a long pause. Escape to cover and return use the same footprint.
    let hop = |p: f32| {
        let u = ((p.fract() - 0.07) / 0.84).clamp(0., 1.);
        (p.floor() + u, 4. * u * (1. - u))
    };
    let march = |clock: f32| {
        let beats = (clock / 3.74).rem_euclid(4.);
        let phase = beats.fract() * 3.74;
        let pace = (phase * 2.8).min(2.);
        let (dist, rise) = hop(pace);
        let a = (beats.floor() + dist * 0.5) * PI * 0.5;
        let axis = Vec2::from_angle(a);
        let frame = if pace < 2. {
            frame(pace) / 2
        } else {
            6 + (phase * 4.) as u8 % 6
        };
        (axis * 0.52, axis.perp(), rise * 0.12, frame)
    };
    let (offset, dir, height, frame) = if (0. ..4.8).contains(&alarm) {
        let from = march(t - alarm).0;
        let exit = Vec2::new(rotation.x, -rotation.y).rotate(away) * 1.08;
        if alarm < 0.48 {
            let (d, r) = hop(alarm * 2. / 0.48);
            (
                from.lerp(exit, d * 0.5),
                exit - from,
                r * 0.17,
                frame(alarm * 2. / 0.48) / 2,
            )
        } else if alarm < 3.6 {
            (exit, -exit, 0., 10)
        } else {
            let end = march(t - alarm + 4.8).0;
            let pace = (alarm - 3.6) * 2.5;
            let (d, r) = hop(pace);
            (
                exit.lerp(end, d / 3.),
                end - exit,
                r * 0.14,
                frame(pace) / 2,
            )
        }
    } else {
        march(t)
    };
    Pose {
        species: Species::Hare,
        frame,
        height,
        offset: rotation.rotate(offset),
        orientation: face(rotation.rotate(dir)),
        scale: 1.,
    }
}

fn birds(family: Family, i: f32, t: f32, alarm: f32) -> Pose {
    let (species, radius, speed, altitude, beat) = match family {
        Family::Kite => (Species::Kite, 3.87, 0.55, 4.15, 1.25),
        Family::Swifts => (Species::Swift, 2.81 - 0.32 * i, 1.58, 2.28, 4.7),
        _ => (Species::Rook, 1.36 + i * 0.16, 1.98, 3.08, 3.1),
    };
    let perch = Vec2::from_angle(i * TAU / 3.) * 0.46;
    let elapsed = alarm - 0.145 * i;
    let launch = if species == Species::Rook {
        if !(0. ..5.58).contains(&elapsed) {
            return Pose {
                species: Species::Perched,
                offset: perch,
                height: 0.,
                frame: frame(t * 0.64 + i * 0.81),
                orientation: face(perch + Vec2::X * 0.11 * (t * 1.88 + i).sin()),
                scale: 1. + 0.07 * i,
            };
        }
        smooth(elapsed / 1.04) * smooth((5.58 - elapsed) / 1.42)
    } else {
        1.
    };
    let angle = t * speed + i * 1.1;
    let (s, c) = angle.sin_cos();
    let axis = Vec2::new(c, 0.74 * s);
    let glide = (t * 1.81 + i).sin()
        > if species == Species::Kite {
            -0.72
        } else {
            0.52
        };
    let wing = if glide && launch > 0.96 {
        0
    } else {
        frame(t * beat + i * 0.29)
    };
    let vertical = 0.085 * (t * beat * TAU).cos() + 0.46 * (angle * 2. + i).sin();
    let pitch = if species == Species::Rook {
        if elapsed < 1. {
            -0.53 * (1. - launch)
        } else {
            0.36 * (1. - launch)
        }
    } else {
        -0.12 * (angle * 2. + i).cos()
    };
    let heading = face(Vec2::new(-s, 0.74 * c));
    Pose {
        species,
        frame: wing,
        offset: if species == Species::Rook {
            perch + axis * radius * launch
        } else {
            axis * radius
        },
        orientation: heading
            * Quat::from_rotation_x(pitch)
            * Quat::from_rotation_z(-launch * (0.34 + 0.18 * c)),
        height: 0.13 + launch * (altitude + vertical),
        scale: 1. - 0.08 * i,
    }
}

pub(super) fn sample(home: &Home, member: u8, now: f32) -> Pose {
    let t = now + home.phase;
    let i = member as f32;
    let alarm = now - home.alarm;
    match home.family {
        Family::Hare => hare(t, alarm, Vec2::from_angle(home.phase), home.away),
        Family::Mallards => ducks(member, t, alarm),
        Family::Butterflies => {
            let a = t * 1.33 + i * 2.52;
            let sway = (t * 3.86 + i).sin();
            let offset = Vec2::new(a.cos() * 0.74 + 0.14 * sway, 0.57 * (a * 1.52).sin());
            let flutter = if (0. ..3.).contains(&alarm) {
                (PI * alarm / 3.).sin()
            } else {
                0.
            };
            let dir = Vec2::new(-a.sin(), (a * 1.52).cos());
            Pose {
                species: if member == 0 {
                    Species::Copper
                } else {
                    Species::Blue
                },
                frame: frame((5.3 + 0.4 * i) * t + 0.32 * sway),
                offset,
                height: 0.43 + 0.18 * (2.7 * a).cos() + 0.072 * sway + 0.68 * flutter,
                orientation: face(dir) * Quat::from_rotation_z(0.43 * sway),
                scale: 1. - 0.13 * i,
            }
        }
        family => birds(family, i, t, alarm),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn brood_opens_and_closes_ranks_without_hitting_the_next_tail() {
        let mut range = (1.0_f32, 0.0_f32);
        for step in 0..2000 {
            let t = step as f32 / 40.;
            let alarm = t.rem_euclid(12.);
            for i in 1..4 {
                let gap = swimming(i, t, alarm).distance(swimming(i - 1, t, alarm));
                assert!(gap > [0., 0.50, 0.37, 0.26][i as usize]);
                if i == 3 {
                    range = (range.0.min(gap), range.1.max(gap));
                }
            }
        }
        assert!(range.1 - range.0 > 0.22);
    }

    #[test]
    fn all_poses_remain_inside_their_culling_circle_during_alarm_and_recovery() {
        for family in [
            Family::Kite,
            Family::Rooks,
            Family::Swifts,
            Family::Mallards,
            Family::Butterflies,
            Family::Hare,
        ] {
            let h = Home {
                family,
                at: Vec3::ZERO,
                phase: 17.31,
                alarm: 1.,
                away: Vec2::Y,
            };
            for m in 0..family.members() {
                for step in 0..250 {
                    let p = sample(&h, m, step as f32 / 25.);
                    assert!(p.offset.length() <= family.radius());
                    assert!(
                        p.orientation.is_normalized() && p.height >= 0.,
                        "{family:?} {m} at {step}: y={}, {:?}",
                        p.height,
                        p.orientation
                    );
                    assert!(p.frame < 12);
                }
            }
        }
    }
}
