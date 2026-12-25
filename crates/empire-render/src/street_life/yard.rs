//! Four birds share a little patch of ground. All motion is sampled on the town
//! clock, including the start of a fright; no independent timers to run in fog.
use bevy::prelude::*;
use std::f32::consts::{PI, TAU};

mod plumage;

pub(super) use plumage::draw;
pub(super) const FRAMES: u8 = 18;

fn ease(x: f32) -> f32 {
    let t = x.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

fn bearing(delta: Vec2) -> f32 {
    delta.x.atan2(delta.y)
}

fn turn(a: f32, b: f32, fraction: f32) -> f32 {
    a + ((b - a + PI).rem_euclid(TAU) - PI) * ease(fraction)
}

// A chick follows a little late, then pecks twice in the time the hen pecks once.
fn forage(index: u8, clock: f32) -> (Vec2, f32, u8) {
    const COCK: [Vec2; 4] = [
        Vec2::new(-0.61, -0.12),
        Vec2::new(-0.34, 0.20),
        Vec2::new(-0.56, 0.14),
        Vec2::new(-0.24, -0.09),
    ];
    const HEN: [Vec2; 4] = [
        Vec2::new(0.16, 0.11),
        Vec2::new(0.03, -0.10),
        Vec2::new(0.37, -0.13),
        Vec2::new(0.26, 0.14),
    ];
    let (stops, delay, offset) = match index {
        0 => (COCK, 0., Vec2::ZERO),
        1 => (HEN, 0., Vec2::ZERO),
        2 => (HEN, 0.20, Vec2::new(0.207, -0.100)),
        _ => (HEN, 0.36, Vec2::new(0.260, 0.125)),
    };
    let beat = if index == 0 { 3.47 } else { 2.62 };
    let lap = ((clock - delay) / beat).rem_euclid(4.);
    let i = lap.floor() as usize % 4;
    let t = lap.fract() * beat;
    let here = stops[i];
    let there = stops[(i + 1) % 4];
    let leg = there - here;
    let travel = leg.length() / 0.43;
    let target = bearing(leg);
    let stride = t / travel;
    if stride < 1. {
        let steps = (leg.length() / if index < 2 { 0.18 } else { 0.10 }).round();
        return (
            here.lerp(there, stride) + offset,
            target,
            6 + (stride * steps * 6.) as u8 % 6,
        );
    }
    let rest = t - travel;
    let next = bearing(stops[(i + 2) % 4] - there);
    let glance = (clock * 3.6 + index as f32 * 1.9).sin() * 0.36;
    let face = target + glance * ease(rest * 3.);
    let yaw = turn(face, next, 1. - (beat - t) / 0.48);
    let frame = if beat - t < 0.48 || (index == 0 && i == 1) {
        1 // watch the street before moving on
    } else {
        let rate = if index < 2 { 10. } else { 17. };
        [0, 2, 3, 4, 5, 4, 2, 0, 0, 1, 1, 0][(rest * rate) as usize % 12]
    };
    (there + offset, yaw, frame)
}

fn startle(index: u8, clock: f32, elapsed: f32) -> (Vec2, f32, u8) {
    let (start, facing, _) = forage(index, clock - elapsed);
    let shelter = match index {
        0 => Vec2::new(-0.68, -0.23),
        1 => Vec2::new(0.24, -0.23),
        2 => Vec2::new(0.47, -0.22),
        _ => Vec2::new(0.64, -0.18),
    };
    let run = elapsed - 0.10;
    let delta = shelter - start;
    let yaw = bearing(delta);
    let dash = 0.13 + delta.length() / 1.32;
    if run < 0. {
        return (start, turn(facing, yaw, elapsed * 10.), 1);
    }
    if run < dash {
        let t = run / dash;
        return (
            start.lerp(shelter, 1. - (1. - t).powi(2)),
            yaw,
            12 + (run * 24.) as u8 % 6,
        );
    }
    let back = elapsed - 1.95 - 0.26 * index as f32;
    let watch = (clock * 6.).sin() * 0.29;
    let alert = turn(yaw, watch, (run - dash) / 0.32);
    if back < 0. {
        return (shelter, alert, 1);
    }
    // Rejoin the moving family at the end of the walk, not at its current
    // position. Chasing a moving target with a lerp makes birds slide sideways.
    let (end, arrival, _) = forage(index, clock - back + 1.);
    let course = bearing(end - shelter);
    let heading = turn(
        turn(alert, course, back / 0.16),
        arrival,
        (back - 0.78) / 0.22,
    );
    (
        shelter.lerp(end, ease(back)),
        heading,
        6 + (back * 17.) as u8 % 6,
    )
}

pub(super) fn pose(seed: u32, index: u8, time: f32, since_alarm: f32) -> (Vec2, f32, u8, u8) {
    let code = seed.wrapping_mul(0x9e37_79b9);
    let clock = time + (code >> 16) as f32 * (23. / 65536.);
    let elapsed = since_alarm - [0., 0.07, 0.17, 0.12][index as usize];
    let (mut p, mut yaw, frame) = if (0. ..2.95 + 0.26 * index as f32).contains(&elapsed) {
        startle(index, clock, elapsed)
    } else {
        forage(index, clock)
    };
    if code & 1 != 0 {
        p.x = -p.x;
        yaw = -yaw;
    }
    (p, yaw, index.min(2), frame)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn flock_stays_in_yard_and_rejoins_without_teleporting() {
        for i in 0..4 {
            for seed in [0, 1, 19, u32::MAX] {
                let mut last = pose(seed, i, 0., 100.).0;
                for step in 1..600 {
                    let t = step as f32 / 60.;
                    let since = t - 2.;
                    let (p, yaw, bird, frame) = pose(seed, i, t, since);
                    assert!(p.x.abs() <= 0.75 && p.y.abs() <= 0.34);
                    assert!(bird < 3 && frame < FRAMES && yaw.is_finite());
                    assert!(p.distance(last) < 0.05);
                    if since > 4. {
                        assert_eq!(p, pose(seed, i, t, 100.).0);
                    }
                    last = p;
                }
            }
        }
    }
}
