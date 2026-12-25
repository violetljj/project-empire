use super::{CREAM, DARK, Rig};
use bevy::prelude::*;

pub(super) fn hare(k: &mut Rig, frame: u8) {
    let pelt = [0.255, 0.143, 0.072];
    let flank = [0.27, 0.145, 0.063];
    let moving = frame < 6;
    let lift = if moving {
        [0., 0.48, 1., 1., 0.65, 0.12][frame as usize]
    } else {
        0.
    };
    let listen = if moving {
        0.
    } else {
        [0., 0.18, 0., 0.74, 1., 0.83][frame as usize - 6]
    };
    let rump = Vec3::new(0., 0.107, -0.055 - 0.044 * lift);
    let shoulders = Vec3::new(0., 0.10 + 0.055 * listen, 0.073 + 0.059 * lift);
    let head = shoulders
        + Vec3::new(
            0.,
            -0.015 + 0.09 * listen + 0.033 * lift,
            0.082 - 0.035 * listen,
        );
    k.spindle(
        rump - Vec3::Z * 0.121,
        shoulders + Vec3::Z * 0.061,
        0.097,
        0.105,
        pelt,
    );
    k.spindle(
        shoulders - Vec3::Z * 0.079,
        head + Vec3::Y * 0.036,
        0.081,
        0.082,
        pelt,
    );
    k.spindle(
        head - Vec3::Z * 0.07,
        head + Vec3::Z * 0.092,
        0.059,
        0.072,
        pelt,
    );
    k.spindle(
        head + Vec3::new(0., -0.023, 0.024),
        head + Vec3::new(0., -0.028, 0.10),
        0.037,
        0.038,
        CREAM,
    );
    k.bead(head + Vec3::new(0., -0.012, 0.087), 0.011, DARK);
    k.spindle(
        rump - Vec3::Z * 0.062,
        rump + Vec3::new(0., 0.063, -0.155),
        0.045,
        0.048,
        CREAM,
    );
    for s in [-1., 1.] {
        let eye = head + Vec3::new(s * 0.051, 0.018, 0.032);
        let cheek = head + Vec3::new(s * 0.024, -0.023, 0.053);
        k.spindle(
            cheek - Vec3::Z * 0.047,
            cheek + Vec3::Z * 0.041,
            0.027,
            0.029,
            [0.592, 0.398, 0.212],
        );
        k.spindle(
            eye - Vec3::Z * 0.028,
            eye + Vec3::Z * 0.019,
            0.011,
            0.020,
            [0.63, 0.431, 0.23],
        );
        k.bead(eye + Vec3::X * s * 0.006, 0.013, DARK);
        k.bead(eye + Vec3::new(0.016 * s, 0.005, 0.004), 0.0038, CREAM);
        for j in 0..3 {
            let root = cheek + Vec3::new(s * 0.017, -0.002, 0.011);
            k.0.beam(
                root.to_array(),
                (root
                    + Vec3::new(
                        s * 0.065,
                        0.011 - j as f32 * 0.009,
                        0.028 - j as f32 * 0.012,
                    ))
                .to_array(),
                0.0014,
                0.0012,
                [0.56, 0.453, 0.281],
            );
        }
        let rear = rump + Vec3::new(s * 0.055, 0., -0.014);
        k.spindle(
            rear + Vec3::new(0., 0.003, -0.087),
            rear + Vec3::new(0., -0.037, 0.102),
            0.055,
            0.082,
            [0.29, 0.155, 0.069],
        );
        // Short umber guard hairs over the paler hip, swept towards the tail.
        for i in 0..15 {
            let a = i as f32 * 2.4;
            let r = 0.017 + 0.004 * (i % 5) as f32;
            let pos = rear
                + Vec3::new(
                    s * (0.037 + 0.013 * a.cos()),
                    0.046 + 0.018 * a.sin(),
                    r * a.cos(),
                );
            k.panel(
                [
                    pos + Vec3::X * 0.005,
                    pos - Vec3::X * 0.005,
                    pos - Vec3::new(0., 0.005, 0.046),
                ],
                flank,
            );
        }
        let base = head + Vec3::new(s * 0.021, 0.029, -0.018);
        let twitch = (frame as f32 * 1.54 + s).sin() * 0.025;
        let ear = base
            + Vec3::new(
                0.039 * s + twitch,
                0.137 + 0.045 * listen - 0.064 * lift,
                -0.09 - 0.078 * lift + 0.061 * listen,
            );
        k.spindle(base, ear, 0.027, 0.019, flank);
        k.spindle(
            base.lerp(ear, 0.72),
            ear + Vec3::Y * 0.012,
            0.018,
            0.011,
            DARK,
        );
        let pink = Vec3::new(0., 0.009, 0.013);
        k.spindle(
            base + pink,
            base.lerp(ear, 0.81) + pink,
            0.013,
            0.011,
            [0.58, 0.259, 0.174],
        );
        let hip = rump + Vec3::new(s * 0.057, 0.048, 0.);
        let ankle = Vec3::new(s * 0.064, 0.016, -0.093 - 0.11 * lift);
        k.spindle(hip, ankle, 0.044, 0.065, flank);
        k.spindle(
            ankle - Vec3::Z * 0.03,
            ankle + Vec3::Z * 0.113,
            0.025,
            0.018,
            pelt,
        );
        let paw = Vec3::new(s * 0.038, 0.014 + 0.034 * lift, 0.093 + 0.108 * lift);
        k.spindle(shoulders + Vec3::X * (s * 0.033), paw, 0.027, 0.028, flank);
        k.spindle(
            paw - Vec3::Z * 0.022,
            paw + Vec3::Z * 0.047,
            0.016,
            0.015,
            CREAM,
        );
    }
}
