//! Waterline rig: the host reports a bearing of fire. Only a broadside
//! gunship needs to bring its beam, rather than its stem, to that bearing.
use super::DesktopEntityActivity;
use bevy::prelude::*;
use empire_contracts::generated::SIM_TPS;
use std::f32::consts::FRAC_PI_2;

pub(super) fn steer(
    at: Quat,
    bearing: Quat,
    action: DesktopEntityActivity,
    dt: f32,
    broadside: bool,
) -> Quat {
    use DesktopEntityActivity::{Attack, Death, Idle};
    if matches!(action, Idle | Death) || dt <= 0. {
        return at;
    }
    // Only the starboard group runs in when this rig recoils. Keep both
    // banks available for a shot that is already away during the turn.
    let target = if broadside && action == Attack {
        bearing * Quat::from_rotation_y(-FRAC_PI_2)
    } else {
        bearing
    };
    let d = (at.inverse() * target) * Vec3::Z;
    let max = dt * if broadside { 1.68 } else { 2.52 };
    let turn = (d.x.atan2(d.z) * (1. - (-7. * dt).exp())).clamp(-max, max);
    (at * Quat::from_rotation_y(turn)).normalize()
}

// vessel_motion.py::recoil holds to 20%, peaks at one third and settles
// by 80%. Strike hard once, then spend the longer part paying out the
// tackle. Fire siphons reload faster than cannon so shorten recovery.
pub(super) fn salvo(age: f32, interval: u32) -> Option<f32> {
    let span = (interval as f32 * 0.90 / SIM_TPS as f32).min(0.82);
    let time = age.max(0.) / SIM_TPS as f32;
    if time > span || span <= 0. {
        return None;
    }
    let kick = 0.132_f32.min(span * 0.31);
    let key = if time <= kick {
        7. + 5. * (time / kick)
    } else {
        12. + 18. * ((time - kick) / (span - kick))
    };
    Some(key / 37.)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_same_bearing_needs_different_hulls() {
        let aim = Quat::from_rotation_y(FRAC_PI_2);
        for broadside in [true, false] {
            let mut at = Quat::IDENTITY;
            for _ in 0..120 {
                at = steer(at, aim, DesktopEntityActivity::Attack, 1. / 60., broadside);
            }
            let bore = if broadside { Vec3::X } else { Vec3::Z };
            assert!((at * bore).distance(aim * Vec3::Z) < 0.001);
            for action in [DesktopEntityActivity::Idle, DesktopEntityActivity::Death] {
                assert_eq!(steer(at, Quat::IDENTITY, action, 0.1, broadside), at);
            }
        }
    }

    #[test]
    fn no_kick_before_the_release_or_second_kick_during_a_long_reload() {
        for interval in [11, 12, 42, 140] {
            assert_eq!(salvo(-0.1, interval), Some(7. / 37.));
            let mut last = 0.;
            for i in 0..interval * 10 {
                if let Some(p) = salvo(i as f32 / 10., interval) {
                    assert!(p >= last);
                    last = p;
                }
            }
            assert!(last > 0.79);
            assert_eq!(salvo(interval as f32, interval), None);
        }
    }
}
