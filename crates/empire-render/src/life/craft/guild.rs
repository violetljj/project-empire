//! The small standard at a hall or castle. Unlike the public claim,
//! this is a working guild flag: oak socket, a forged lancelet and a
//! split-weight cloth with a lozenge and four petals picked out in flax.
use super::{Batch, Fly};
use crate::architecture::Kit;
use bevy::prelude::*;

const OAK: [f32; 3] = [0.056, 0.025, 0.012];
const BLACK: [f32; 3] = [0.044, 0.039, 0.037];
const GILT: [f32; 3] = [0.82, 0.455, 0.093];
const BRASS: [f32; 3] = [0.325, 0.141, 0.027];
const SOCKET: [f32; 3] = [0.014, 0.087, 0.101];
const STONE: [f32; 3] = [0.149, 0.121, 0.093];

impl Batch {
    // The same PBR encoding as the territorial post. Keep the bevels
    // and alloy changes in the single, already fogged street batch.
    pub(super) fn mount(&mut self, kit: Kit) {
        let data = kit.fitting();
        let start = self.positions.len() as u32;
        let n = data.points.len();
        let frame = self.frame;
        self.positions.extend(
            data.points
                .into_iter()
                .map(|p| frame.transform_point(Vec3::from(p)).to_array()),
        );
        self.normals.extend(data.normals.into_iter().map(|a| {
            (frame.rotation * (Vec3::from(a) / frame.scale))
                .normalize_or(Vec3::Y)
                .to_array()
        }));
        self.indices
            .extend(data.indices.into_iter().map(|i| start + i));
        self.uv.extend(data.finish);
        self.motion.resize(self.motion.len() + n, [0., 0.]);
        self.colours.extend(data.colours);
    }

    pub(super) fn standard(&mut self, h: f32, colour: Vec3, fly: Fly) {
        let mut k = Kit::default();
        k.turned(
            Vec3::ZERO,
            16,
            &[
                (-0.074, 0.154, BLACK),
                (0.008, 0.151, STONE),
                (0.036, 0.138, BRASS),
                (0.045, 0.117, BLACK),
                (0.06, 0.104, SOCKET),
                (0.152, 0.067, BRASS),
                (0.17, 0.076, GILT),
                (0.184, 0.068, BLACK),
                (0.198, 0.058, BRASS),
                (0.249, 0.047, GILT),
                (0.262, 0.048, OAK),
                (0.422, 0.037, BLACK),
                (0.435, 0.039, BRASS),
                (0.449, 0.038, OAK),
                (h - 0.615, 0.031, OAK),
                (h - 0.107, 0.026, BRASS),
                (h - 0.074, 0.041, GILT),
                (h - 0.055, 0.032, BLACK),
                (h, 0.022, GILT),
                (h + 0.019, 0.037, BRASS),
                (h + 0.043, 0.023, GILT),
            ],
        );
        // The eight chased leaves tie a plain roadside socket back
        // to the tall town standard. Set them into the patinated neck.
        for i in 0..8 {
            let (x, z) = (i as f32 * std::f32::consts::FRAC_PI_4).sin_cos();
            let radial = Vec3::new(x, 0., z);
            let toe = radial * 0.102 + Vec3::Y * 0.058;
            let tip = radial * 0.064 + Vec3::Y * 0.156;
            let back = toe.lerp(tip, 0.39) + radial * 0.0025;
            let high = back + radial * 0.013;
            let edge = Vec3::Y.cross(radial) * 0.016;
            for (i, c) in [(-1., BRASS), (1., GILT)] {
                let mid = back + edge * i;
                for mut face in [[mid, high, toe], [mid, tip, high]] {
                    if i < 0. {
                        face.reverse();
                    }
                    k.face(&face.map(|v| v.to_array()), c);
                }
            }
        }
        // A lanceolate blade and a recessed middle hollow, not a cone.
        k.pinion(
            Vec3::Y * (h + 0.026),
            Vec3::Y * (h + 0.16),
            -Vec3::Z * 0.003,
            0.054,
            [BRASS, SOCKET, GILT],
        );
        for drop in [
            0.137,
            if matches!(fly, Fly::Square) {
                0.605
            } else {
                0.566
            },
        ] {
            k.turned(
                Vec3::Y * (h - drop),
                10,
                &[
                    (-0.032, 0.029, BLACK),
                    (-0.011, 0.042, BRASS),
                    (0.021, 0.043, GILT),
                    (0.03, 0.03, BLACK),
                ],
            );
            // A small folded leather tab straps the eye of the hoist to
            // the metal collar. It stays inside the pinned first span.
            let at = Vec3::new(0.056, h - drop, -0.01);
            k.beam(
                [0.014, h - drop, 0.017],
                [0.073, h - drop, 0.004],
                0.026,
                0.015,
                BRASS,
            );
            k.dowel(
                at - Vec3::Z * 0.015,
                at + Vec3::Z * 0.026,
                0.011,
                0.009,
                Vec3::from(GILT),
            );
        }
        self.mount(k);
        // Store each vertex of the fabric once. Continuous normals across
        // a pleat, not the old grid of independently lit rectangles.
        let f = self.frame;
        let pin = f.translation;
        let size = f.scale;
        let phase = pin.dot(Vec3::new(1.37, 0., 0.93));
        let start = self.positions.len();
        let top = [
            0., 0.042, 0.085, 0.236, 0.362, 0.5, 0.638, 0.764, 0.915, 0.958, 1.,
        ];
        const COLS: usize = 16;
        for (row, &v) in top.iter().enumerate() {
            for col in 0..=COLS {
                let u = col as f32 / COLS as f32;
                let (rest, run) = cloth(u, v, h, fly);
                let pos = pin + rest * size;
                let index = self.positions.len() as u32;
                self.positions.push(pos.to_array());
                self.colours.push(colour.extend(1.).to_array());
                // UV0.y >= 2 distinguishes a full flag from hanging sheets.
                self.uv.push([u, 2. + v]);
                self.motion.push([run, phase]);
                if col > 0 && row > 0 {
                    let a = index - (COLS + 2) as u32;
                    self.indices
                        .extend([a, index - 1, a + 1, a + 1, index - 1, index]);
                }
            }
        }
        let positions = &self.positions[start..];
        let at = |i| Vec3::from(positions[i]);
        for i in 0..positions.len() {
            let j = i % (COLS + 1);
            let across = at(i + usize::from(j < COLS)) - at(i - usize::from(j > 0));
            let down = at(if i + COLS + 1 < positions.len() {
                i + COLS + 1
            } else {
                i
            }) - at(if i > COLS { i - COLS - 1 } else { i });
            self.normals
                .push(down.cross(across).normalize_or(Vec3::Z).to_array());
        }
    }
}

fn cloth(u: f32, v: f32, h: f32, fly: Fly) -> (Vec3, f32) {
    // Cut the fork out of a sheet *after* draping. Feeding the stretched
    // UVs back into the wind made a false, dark diagonal through the fly.
    let (run, length, drop) = match fly {
        Fly::Forked => (
            u - (1. - (2. * v - 1.).abs()) * u.powi(3) * 0.211,
            0.895,
            0.53 * v,
        ),
        Fly::Tapered => (u, 1.011, 0.53 * (v + (0.5 - v) * 0.83 * u)),
        Fly::Square => (u, 0.71, 0.565 * v),
    };
    let reach = run * length + 0.037;
    let tension = (run * 7.8 + v * 1.42).sin() * 0.057;
    // Keep most of the woven pleat between the two ties and the emblem.
    // Let the moving tail stream out instead of doubling the wind wave.
    let fold = run * (tension + (13.5 * run - 2.1 * v).sin() * 0.022) * (1.32 - 0.97 * run);
    let sag = 0.054 * run + 0.098 * run * (1. - run);
    let rest = Vec3::new(
        reach * 0.982 + fold * 0.189,
        h - 0.079 - drop - sag - tension * 0.26 * run,
        -reach * 0.189 + fold * 0.982,
    );
    (rest, run)
}
