//! Civic silhouettes seen against the entrance paving. Shape the outer
//! eave and the helm first; the small pins should melt into the band at
//! ordinary town zoom, not replace a readable profile.
use super::metalwork::{plinth, sweep};
use super::*;
use std::f32::consts::TAU;

pub(super) fn watch_drum(k: &mut Casting) {
    plinth(k, ASH, BRONZE);
    for side in [-1., 1.] {
        let x = side * 0.217;
        k.drum([x, 0.368, 0.], 0.042, 0.029, 0.746, 12, RED);
        for h in [0.396, 0.957, 1.045] {
            k.drum([x, h, 0.], 0.046, 0.042, 0.026, 12, BRONZE);
            k.drum([x, h + 0.024, 0.], 0.043, 0.045, 0.009, 12, GOLD);
        }
        // The outer key projects only to the eave. A real bracket
        // carries the lantern; nothing is suspended on a flat red bar.
        k.beam([x, 0.945, 0.], [x, 1.075, 0.138], 0.03, 0.034, BARK);
        k.beam([x, 1.067, -0.122], [x, 1.067, 0.162], 0.041, 0.035, RED);
        k.drum([x, 0.925, 0.142], 0.007, 0.007, 0.136, 6, BRONZE);
        k.pin([x, 0.859, 0.142], [0.046, 0.082, 0.046], RED.tint(1.32));
        for h in [0.775, 0.929] {
            k.drum([x, h, 0.142], 0.028, 0.028, 0.017, 8, GOLD);
        }
        k.drum([x, 0.666, 0.142], 0.014, 0.006, 0.111, 8, RED);
    }
    k.boxed([0., 1.056, 0.], [0.557, 0.064, 0.126], BARK);
    k.boxed([0., 1.092, 0.], [0.511, 0.051, 0.183], RED);
    k.boxed([0., 0.741, 0.], [0.488, 0.041, 0.038], GOLD);
    canopy(k);
    for s in [-1.0_f32, 1.] {
        let p = |z: f32| Vec3::new(0., 0.741, s * z);
        k.cut(RED, |mesh, c| {
            mesh.dowel(p(0.), p(0.119), 0.182, 0.161, c.into())
        });
        k.cut(MARBLE, |mesh, c| {
            mesh.dowel(p(0.118), p(0.127), 0.163, 0.157, c.into())
        });
    }
    hoop(k, 0.741, 0.136, 0.177, 0.023, BRONZE);
    hoop(k, 0.741, 0.131, 0.145, 0.008, GOLD);
    // Small boss, not the sharp red target of a unit order.
    k.pin([0., 0.741, 0.126], [0.067, 0.067, 0.016], RED);
    k.pin([0., 0.741, 0.139], [0.033, 0.033, 0.009], GOLD);
}

fn canopy(k: &mut Casting) {
    // A concave fired-tile sweep with lifted hips. From ridge to
    // drip, every rafter, brass arris and bargeboard uses the same curve.
    for side in [-1., 1.] {
        let pitch = |u: f32, t: f32| {
            let rise = 0.209 * t.powf(1.71) + (1. - t) * 0.067 * u.powi(4);
            Vec3::new(
                u * (0.303 - 0.162 * t),
                1.113 + rise,
                side * 0.198 * (1. - t),
            )
        };
        k.cut(SLATE, |mesh, c| {
            mesh.relief(14, 4, |i, j| {
                let t = j as f32 / 4.;
                let u = side * (1. - i as f32 / 7.);
                let tile = if i % 2 == 0 { 0.006 } else { 0. };
                let at = pitch(u, t) + Vec3::Y * tile;
                (at, Vec3::from(c) * (0.71 + 48. * tile + 0.14 * t))
            })
        });
        for i in 0..8 {
            let foot = |j| pitch(j as f32 / 4. - 1., 0.).to_array();
            k.beam(foot(i), foot(i + 1), 0.033, 0.031, RED);
        }
        let gable = Vec3::new(side * 0.218, 1.101, 0.).to_array();
        for i in 0..4 {
            let edge = |j| pitch(side, j as f32 * 0.25).to_array();
            let return_edge = |j: i32| {
                let p = pitch(side, j as f32 * 0.25);
                p.with_z(-p.z).to_array()
            };
            k.face(&[edge(i), edge(i + 1), gable], BARK);
            k.face(&[return_edge(i + 1), return_edge(i), gable], BARK);
            k.beam(edge(i), edge(i + 1), 0.027, 0.023, GOLD);
            k.beam(return_edge(i), return_edge(i + 1), 0.027, 0.023, GOLD);
        }
    }
    k.beam(
        [-0.162, 1.322, 0.],
        [0.162, 1.322, 0.],
        0.043,
        0.041,
        BRONZE,
    );
    for s in [-1., 1.] {
        k.beam(
            [s * 0.119, 1.327, 0.],
            [s * 0.176, 1.371, 0.],
            0.026,
            0.034,
            GOLD,
        );
    }
}

pub(super) fn wolf(k: &mut Casting) {
    k.drum([0., -0.031, 0.], 0.221, 0.207, 0.104, 18, ASH);
    k.drum([0., 0.073, 0.], 0.207, 0.117, 0.168, 18, SLATE);
    k.drum([0., 0.231, 0.], 0.099, 0.077, 0.734, 12, BARK);
    for y in [0.243, 0.661, 0.893] {
        k.drum([0., y, 0.], 0.102, 0.106, 0.063, 12, BRONZE);
        k.drum([0., y + 0.011, 0.], 0.107, 0.107, 0.016, 12, GOLD);
    }
    k.beam(
        [-0.295, 0.924, 0.],
        [0.295, 0.924, 0.],
        0.046,
        0.063,
        BRONZE,
    );
    // From throat through crest to the upturned muzzle. The line of
    // the nose is not a box nailed to a truncated pyramid.
    sweep(
        k,
        [
            [0., 0.893, -0.033],
            [0., 0.992, -0.057],
            [0., 1.076, -0.055],
            [0., 1.127, -0.003],
            [0., 1.141, 0.052],
            [0., 1.155, 0.101],
            [0., 1.196, 0.167],
        ],
        [0.079, 0.117, 0.134, 0.116, 0.078, 0.056, 0.035],
        Vec3::X,
        BRONZE,
    );
    k.pin([0., 1.197, 0.174], [0.041, 0.026, 0.034], IRON);
    for s in [-1., 1.] {
        let point = [s * 0.127, 1.339, -0.112];
        let inside = [s * 0.033, 1.193, -0.046];
        let outside = [s * 0.134, 1.116, -0.051];
        let back = [s * 0.093, 1.133, -0.124];
        k.face(&[point, inside, outside], BARK);
        k.face(&[point, outside, back], BRONZE);
        k.face(&[point, back, inside], GOLD);
        k.beam(point, outside, 0.018, 0.013, GOLD);
        k.beam(
            [s * 0.111, 1.197, 0.013],
            [s * 0.045, 1.173, 0.096],
            0.027,
            0.028,
            GOLD,
        );
        k.pin([s * 0.073, 1.151, 0.071], [0.013, 0.011, 0.014], IRON);
        for (i, dye) in [RED, MARBLE, JADE].into_iter().enumerate() {
            let x = s * (0.146 + i as f32 * 0.057);
            let end = 0.268 + (i as f32 + s * 0.65).abs() * 0.089;
            let turn = i as f32 * 2.6 + s;
            k.cut(dye, |mesh, c| {
                mesh.linen(2, 6, |j, row| {
                    let v = row as f32 / 6.;
                    let u = j as f32 - 1.;
                    let bend = (v * TAU + turn).sin();
                    let pos = Vec3::new(
                        x + 0.022 * u + 0.029 * v * bend,
                        0.924 + (end - 0.924) * v,
                        0.023 + 0.095 * v + u * 0.016 * bend + 0.036 * v * (turn + v * 4.).cos(),
                    );
                    (
                        pos,
                        Vec3::from(c) * (0.77 + 0.19 * bend + 0.15 * (1. - u.abs())),
                    )
                });
            });
        }
    }
}
