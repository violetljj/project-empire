//! A waterline hull, curved neck and crown lofted in one skin. Both sides
//! of each feather patch share normals. The same 12 poses serve every pond.
use super::{DARK, Species};
use bevy::{
    asset::RenderAssetUsages,
    mesh::{Indices, PrimitiveTopology},
    prelude::*,
};
use std::f32::consts::{PI, TAU};

const CREAM: Vec3 = Vec3::new(0.83, 0.715, 0.507);
const INK: Vec3 = Vec3::new(0.013, 0.011, 0.009);
const DOWN: Vec3 = Vec3::new(0.78, 0.476, 0.102);
const UMBER: Vec3 = Vec3::new(0.104, 0.044, 0.013);

#[derive(Default)]
struct Skin {
    p: Vec<[f32; 3]>,
    c: Vec<[f32; 4]>,
    triangles: Vec<u32>,
}

impl Skin {
    // All rails close on the first vertex instead of a duplicated seam.
    fn rings(&mut self, n: usize, rows: usize, f: impl Fn(usize, f32) -> (Vec3, Vec3)) {
        let base = self.p.len();
        for j in 0..rows {
            for i in 0..n {
                let (pt, col) = f(j, TAU * i as f32 / n as f32);
                self.p.push(pt.to_array());
                self.c.push(col.extend(1.).to_array());
                if j > 0 {
                    let a = base + (j - 1) * n + i;
                    let b = base + (j - 1) * n + (i + 1) % n;
                    self.triangles
                        .extend([a, b, a + n, b, b + n, a + n].map(|k| k as u32));
                }
            }
        }
    }

    fn oval(&mut self, at: Vec3, r: Vec3, turn: Quat, dye: Vec3, n: usize) {
        let m = n / 2;
        self.rings(n, m + 1, |i, a| {
            let (s, c) = a.sin_cos();
            let (y, w) = ((i as f32 / m as f32 - 0.5) * 3.10).sin_cos();
            let u = turn * (r * Vec3::new(s * w, y, c * w));
            (at + u, dye * (0.83 + 0.16 * y))
        });
    }

    fn wake(&mut self, size: f32, beat: f32) {
        // A dark meniscus against the breast, then two broken glints.
        // The outer wave fans away from the tail, never through the head.
        for side in [-1., 1.] {
            for band in 0..3 {
                let at = self.p.len();
                for i in 0..=20 {
                    let t = i as f32 / 20.;
                    let fade = (PI * t).sin().max(0.);
                    let wake = (1. - (1. - t).powi(3)).sqrt();
                    let phase = (10. * t + beat + side).sin();
                    let (x, z, dye) = match band {
                        0 => (
                            0.112 * wake,
                            0.171 - 0.284 * t,
                            Vec3::new(0.041, 0.102, 0.098),
                        ),
                        1 => (
                            0.126 * wake + 0.042 * t * t,
                            0.177 - 0.353 * t,
                            Vec3::new(0.344, 0.489, 0.443),
                        ),
                        _ => (
                            0.144 + 0.11 * t,
                            -0.062 - 0.24 * t,
                            Vec3::new(0.155, 0.285, 0.284),
                        ),
                    };
                    let x = x + 0.004 * phase * fade;
                    for k in [0., 1.] {
                        let width = (0.008 + 0.004 * phase) * fade;
                        self.p
                            .push((Vec3::new(side * (x + width * k), 0.012, z) * size).to_array());
                        self.c
                            .push((dye * (0.78 + 0.16 * phase)).extend(1.).to_array());
                    }
                    if i > 0 {
                        let a = (at + 2 * i - 2) as u32;
                        self.triangles.extend(if side > 0. {
                            [a, a + 1, a + 2, a + 1, a + 3, a + 2]
                        } else {
                            [a, a + 2, a + 1, a + 1, a + 2, a + 3]
                        });
                    }
                }
            }
        }
    }
}

fn feather(kind: Species, row: usize, hour: f32, z: f32) -> Vec3 {
    let (s, c) = hour.sin_cos();
    let stripe = (s * 19. + row as f32 * 1.61).sin() * 0.09;
    let colour = match kind {
        Species::Drake if row < 7 => {
            let grey = Vec3::new(0.44, 0.404, 0.337);
            let rust = Vec3::new(0.198, 0.058, 0.024);
            grey.lerp(rust, ((z - 0.051) * 22.).clamp(0., 1.))
        }
        Species::Drake if row == 8 => CREAM,
        Species::Drake => Vec3::new(0.004, 0.071, 0.049)
            .lerp(Vec3::new(0.012, 0.19, 0.108), s.abs() * 0.81)
            .lerp(
                Vec3::new(0.006, 0.037, 0.036),
                if row > 16 { 0.76 } else { 0. },
            ),
        Species::Hen if row < 8 => Vec3::new(0.31, 0.156, 0.052) * (0.92 + 2.1 * stripe),
        Species::Hen if row > 16 || (row == 14 && c < 0.23) => UMBER,
        Species::Hen => Vec3::new(0.51, 0.285, 0.105),
        _ if row > 16 || (row == 14 && c < 0.22) || (row < 6 && z < -0.014) => UMBER,
        _ if row > 10 => DOWN.lerp(CREAM, 0.41),
        _ => DOWN,
    };
    colour * ((0.28 + row as f32 * 0.175).min(1.) + stripe)
}

pub(super) fn swim(kind: Species, frame: u8) -> Mesh {
    let mut skin = Skin::default();
    let young = kind == Species::Duckling;
    let size = match kind {
        Species::Drake => 1.,
        Species::Hen => 0.921,
        _ => 0.538,
    };
    let size_head = if young { 1.21 } else { 1. };
    let dip = (frame as f32 - 4.).max(0.) / 7.;
    let glance = ((frame as f32 - 2.) * 0.161).min(0.29);
    let turn = Quat::from_rotation_y(glance) * Quat::from_rotation_x(1.23 * dip);
    let crown = Vec3::new(0., if young { 0.174 } else { 0.201 }, 0.119)
        .lerp(Vec3::new(0., 0.052, 0.204), dip);
    let face = |x, y, z| crown + turn * (Vec3::new(x, y, z) * size_head);
    // Horizontal sections: height, fore/aft centre, half beam, half length.
    let hull = [
        (-0.057, 0.015, 0.013, 0.025),
        (-0.034, 0.006, 0.079, 0.117),
        (-0.004, -0.004, 0.104, 0.166),
        (0.028, -0.011, 0.112, 0.191),
        (0.055, -0.015, 0.110, 0.201),
        (0.078, -0.012, 0.103, 0.194),
        (0.095, 0.001, 0.09, 0.176),
        (0.113, 0.064, 0.063, 0.102),
        (0.123, 0.101, 0.051, 0.058),
        (0.134, 0.103, 0.045, 0.049),
        (0.148, 0.107, 0.044, 0.046),
    ];
    let skull = [
        (-0.043, 0.049, 0.049),
        (-0.031, 0.056, 0.061),
        (-0.017, 0.059, 0.066),
        (0.001, 0.058, 0.067),
        (0.013, 0.057, 0.064),
        (0.023, 0.054, 0.06),
        (0.034, 0.048, 0.055),
        (0.045, 0.039, 0.046),
        (0.054, 0.026, 0.033),
        (0.060, 0.014, 0.018),
        (0.062, 0.001, 0.001),
    ];
    skin.rings(32, hull.len() + skull.len(), |j, a| {
        let (s, c) = a.sin_cos();
        let p = if j < hull.len() {
            let (y, z, w, h) = hull[j];
            // The back comes to a point; the shoulders carry more weight.
            let y = y + (-c).max(0.).powi(3) * if j < 7 { 0.031 + dip * 0.022 } else { 0.017 };
            let body = Vec3::new(s * w * (1. + 0.17 * c), y, z + c * h);
            let neck = face(s * 0.046, -0.054, c * 0.051);
            let blend = ((j as f32 - 6.) * 0.232).clamp(0., 1.);
            body.lerp(neck, blend * if young { 1. } else { 0.86 * dip })
        } else {
            let (y, w, h) = skull[j - hull.len()];
            face(w * s, y, c * h)
        };
        (p, feather(kind, j, a, p.z))
    });
    // A spatulate beak with dark nail, slanted jaw and two nostrils.
    let beak = [
        (0.037, 0.022, 0.021),
        (0.059, 0.027, 0.016),
        (0.083, 0.027, 0.009),
        (0.105, 0.029, 0.007),
        (0.122, 0.024, 0.006),
        (0.13, 0.012, 0.005),
        (0.133, 0.001, 0.001),
    ];
    skin.rings(16, beak.len(), |j, a| {
        let (z, w, h) = beak[j];
        let (s, c) = a.sin_cos();
        let tone = match kind {
            Species::Drake => Vec3::new(0.859, 0.425, 0.011),
            Species::Hen => Vec3::new(0.493, 0.146, 0.025),
            _ => Vec3::new(0.142, 0.078, 0.042),
        };
        let z = if young { z * 0.81 } else { z };
        (
            face(s * w, -0.007 - z * 0.17 - c * h, z),
            if j >= 5 || c > 0.55 {
                tone * 0.24
            } else {
                tone
            },
        )
    });
    for s in [-1., 1.] {
        let at = face(s * 0.052, 0.008, 0.026);
        skin.oval(at, Vec3::splat(0.0105 * size_head), turn, INK, 12);
        skin.oval(
            at + turn * Vec3::new(0.008 * s, 0.004, 0.003) * size_head,
            Vec3::splat(0.0028),
            turn,
            CREAM,
            8,
        );
        skin.oval(
            face(0.014 * s, -0.008, if young { 0.058 } else { 0.074 }),
            Vec3::new(0.003, 0.002, 0.006),
            turn,
            INK,
            8,
        );
        let wing = Quat::from_rotation_y(s * 0.235) * Quat::from_rotation_x(0.148 + dip * 0.14);
        let root = Vec3::new(s * 0.071, 0.084, -0.066);
        let tint = match kind {
            Species::Drake => Vec3::new(0.229, 0.201, 0.156),
            Species::Hen => Vec3::new(0.174, 0.081, 0.029),
            _ => DOWN * 0.68,
        };
        skin.oval(root, Vec3::new(0.045, 0.049, 0.145), wing, tint, 22);
        for i in 0..7 {
            let t = i as f32 / 6.;
            let angle = 0.22_f32 + t * 1.32;
            let scale = if young { 0.76 } else { 1. };
            let centre = root
                + wing
                    * Vec3::new(
                        s * 0.04 * angle.cos(),
                        0.044 * angle.sin(),
                        -0.053 + 0.029 * t,
                    );
            let base = if i == 0 || i == 3 {
                CREAM
            } else if i < 3 {
                Vec3::new(0.018, 0.043, 0.165)
            } else {
                tint * (1.38 - t * 0.48)
            };
            skin.oval(
                centre,
                Vec3::new(0.012, 0.013, 0.081) * scale,
                wing,
                if young { tint } else { base },
                12,
            );
        }
        if kind == Species::Hen {
            for i in 0..4 {
                for j in 0..4 {
                    let a = i as f32 * 0.34;
                    let p = Vec3::new(
                        s * 0.044 * a.cos(),
                        0.048 * a.sin(),
                        0.01 + j as f32 * 0.024,
                    );
                    skin.oval(
                        root + wing * p,
                        Vec3::new(0.004, 0.006, 0.017),
                        wing,
                        UMBER,
                        8,
                    );
                }
            }
        }
    }
    let rump = Vec3::new(0., 0.10, -0.179);
    skin.oval(
        rump,
        Vec3::new(0.047, 0.021, 0.097),
        Quat::from_rotation_x(0.242 + dip * 0.3),
        if young { UMBER } else { Vec3::from(DARK) },
        16,
    );
    for v in &mut skin.p {
        *v = v.map(|x| x * size);
    }
    skin.wake(size, glance + dip);
    let mut mesh = Mesh::new(
        PrimitiveTopology::TriangleList,
        RenderAssetUsages::RENDER_WORLD,
    );
    mesh.insert_attribute(Mesh::ATTRIBUTE_POSITION, skin.p);
    mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, skin.c);
    mesh.insert_indices(Indices::U32(skin.triangles));
    mesh.compute_area_weighted_normals();
    mesh
}
