//! A territorial standard is a public object, not a coloured selection
//! marker. Turned socket, blackwood, recessed enamel and chased brass all
//! share the existing single staff draw. No individual feather entities.
use crate::architecture::{Kit, patina};
use bevy::{
    asset::RenderAssetUsages,
    mesh::{Indices, PrimitiveTopology},
    prelude::*,
};
use std::f32::consts::TAU;

const GOLD: [f32; 3] = [0.91, 0.516, 0.139];
const BRASS: [f32; 3] = [0.48, 0.218, 0.050];
const RECESS: [f32; 3] = [0.123, 0.049, 0.014];
const JADE: [f32; 3] = [0.016, 0.121, 0.125];
const SHADE: [f32; 3] = [0.008, 0.044, 0.053];
const IRON: [f32; 3] = [0.045, 0.037, 0.033];
const ASH: [f32; 3] = [0.134, 0.055, 0.019];

pub(super) enum Foot {
    Rally,
    Field,
    Deck,
    Cup,
    Zenith,
}

pub(super) fn post(head: f32, foot: Foot) -> Mesh {
    let mut k = Kit::default();
    let low = match foot {
        Foot::Rally => {
            k.turned(
                Vec3::ZERO,
                12,
                &[
                    (-0.115, 0.173, IRON),
                    (0.054, 0.173, BRASS),
                    (0.076, 0.154, RECESS),
                    (0.089, 0.113, IRON),
                    (0.206, 0.081, BRASS),
                    (0.24, 0.064, GOLD),
                ],
            );
            0.216
        }
        Foot::Field => {
            shoe(&mut k);
            crest(&mut k, head);
            0.684
        }
        Foot::Deck => {
            // Flush mooring plate. The royal road has no space for a
            // high masonry drum, but must mark the precise capture tile.
            k.turned(
                Vec3::ZERO,
                24,
                &[
                    (-0.105, 0.363, IRON),
                    (0.016, 0.358, BRASS),
                    (0.028, 0.317, RECESS),
                    (0.029, 0.301, SHADE),
                    (0.033, 0.151, BRASS),
                    (0.064, 0.139, RECESS),
                    (0.083, 0.118, IRON),
                    (0.182, 0.090, GOLD),
                    (0.199, 0.102, BRASS),
                    (0.221, 0.091, RECESS),
                    (0.228, 0.078, IRON),
                ],
            );
            for i in 0..8 {
                let a = i as f32 * TAU / 8.;
                let mark = |r: f32, turn: f32| {
                    let (x, z) = (a + turn).sin_cos();
                    [x * r, 0.037, z * r]
                };
                k.face(
                    &[
                        mark(0.277, 0.),
                        mark(0.212, 0.13),
                        mark(0.16, 0.),
                        mark(0.212, -0.13),
                    ],
                    if i % 2 == 0 { GOLD } else { BRASS },
                );
            }
            crest(&mut k, head);
            0.212
        }
        Foot::Cup => {
            // The enamel lid is part of the permanent altar, not the
            // flag. Only the shaft changes when the court changes hands.
            crest(&mut k, head);
            1.273
        }
        Foot::Zenith => {
            crest(&mut k, head);
            0.126
        }
    };
    // Cut off the shaft *inside* the socket. The few fine metal bands
    // have a section of their own, rather than concentric overlapping caps.
    k.turned(
        Vec3::ZERO,
        14,
        &[
            (low, 0.063, IRON),
            (low + 0.14, 0.054, BRASS),
            (low + 0.165, 0.056, GOLD),
            (low + 0.182, 0.050, ASH),
            (head - 1.35, 0.042, ASH),
            (head - 0.33, 0.042, IRON),
            (head + 0.04, 0.053, BRASS),
            (head + 0.062, 0.081, RECESS),
            (head + 0.099, 0.086, BRASS),
            (head + 0.127, 0.065, GOLD),
            (head + 0.145, 0.048, IRON),
            (head + 0.175, 0.053, BRASS),
            (head + 0.212, 0.072, GOLD),
            (head + 0.267, 0.049, BRASS),
            (head + 0.343, 0.006, GOLD),
        ],
    );
    for offset in [0.085, 0.48, 0.88] {
        k.turned(
            Vec3::Y * (head - offset),
            12,
            &[
                (-0.052, 0.049, RECESS),
                (-0.032, 0.062, BRASS),
                (0.016, 0.062, GOLD),
                (0.029, 0.052, RECESS),
            ],
        );
    }
    let data = k.fitting();
    let mut mesh = Mesh::new(
        PrimitiveTopology::TriangleList,
        RenderAssetUsages::RENDER_WORLD,
    )
    .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, data.points)
    .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, data.normals)
    .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, data.finish)
    .with_inserted_attribute(Mesh::ATTRIBUTE_UV_1, vec![[0f32; 2]; data.colours.len()])
    .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, data.colours)
    .with_inserted_indices(Indices::U32(data.indices));
    patina::bake(&mut mesh);
    mesh
}

fn shoe(k: &mut Kit) {
    let shale = [0.136, 0.118, 0.099];
    let cut = [0.282, 0.231, 0.171];
    let bevel = [0.381, 0.323, 0.242];
    // The lowest dark course meets sloping ground. Two pale, very narrow
    // chamfers pick out the step even when the post sits in a tree shadow.
    k.turned(
        Vec3::ZERO,
        28,
        &[
            (-0.17, 0.431, shale),
            (0.014, 0.446, shale),
            (0.059, 0.444, bevel),
            (0.087, 0.411, cut),
            (0.094, 0.371, IRON),
            (0.111, 0.363, BRASS),
            (0.124, 0.367, GOLD),
            (0.139, 0.349, SHADE),
            (0.149, 0.332, JADE),
            (0.292, 0.246, SHADE),
            (0.311, 0.254, BRASS),
            (0.337, 0.263, GOLD),
            (0.363, 0.238, cut),
            (0.39, 0.209, shale),
            (0.412, 0.17, BRASS),
            (0.434, 0.176, IRON),
            (0.49, 0.135, IRON),
            (0.612, 0.096, BRASS),
            (0.638, 0.118, RECESS),
            (0.667, 0.118, GOLD),
            (0.686, 0.097, BRASS),
            (0.71, 0.083, IRON),
        ],
    );
    // Repoussé petals sit proud of the concave collar. In profile they
    // taper into the moulding, leaving most of the enamel in shadow.
    for i in 0..14 {
        let angle = (i as f32 + 0.5) * TAU / 14.;
        let (x, z) = angle.sin_cos();
        let outward = Vec3::new(x, 0., z);
        let along = Vec3::new(z, 0., -x);
        // A rolled acanthus leaf, not a four-sided spike. The outer
        // margins tuck behind the rim; the rib catches one line of sun.
        k.relief(4, 4, |j, row| {
            let (radius, height, breadth) = [
                (0.246, 0.301, 0.004),
                (0.275, 0.264, 0.018),
                (0.312, 0.211, 0.037),
                (0.338, 0.165, 0.026),
                (0.343, 0.14, 0.008),
            ][row];
            let (x, d, dye) = [
                (-1., -0.012, RECESS),
                (-0.74, 0.004, BRASS),
                (0., 0.014, GOLD),
                (0.68, 0.006, BRASS),
                (1., -0.011, RECESS),
            ][j];
            let tip = outward * (radius + d) + Vec3::Y * height;
            (tip + along * (x * breadth), Vec3::from(dye))
        });
    }
}

fn crest(k: &mut Kit, y: f32) {
    for hand in [-1., 1.] {
        // Open the fan above the head seam. The three outer tips have
        // clear air between them, even behind the flying side of the flag.
        for (i, (x, h, z)) in [
            (0.319, -0.099, 0.036),
            (0.448, 0.036, 0.014),
            (0.542, 0.161, -0.021),
            (0.581, 0.303, -0.072),
        ]
        .into_iter()
        .enumerate()
        {
            let t = i as f32 / 3.;
            let root = Vec3::new(hand * 0.057, y - 0.177 + 0.179 * t, 0.004 - t * 0.068);
            let end = Vec3::new(hand * x, y + h, z);
            let bend = Vec3::new(hand * 0.049, -0.034 - 0.04 * t, 0.019);
            k.pinion(root, end, bend, 0.049 + 0.015 * t, [RECESS, BRASS, GOLD]);
        }
        for i in 0..2 {
            let t = i as f32;
            k.pinion(
                Vec3::new(hand * 0.035, y - 0.157, 0.084),
                Vec3::new(hand * (0.237 + 0.082 * t), y - 0.106 + 0.14 * t, 0.063),
                Vec3::new(hand * 0.012, -0.039, 0.021),
                0.051,
                [SHADE, JADE, GOLD],
            );
        }
    }
    // A cabochon inside a gilt bezel. Put a little four-point rosette
    // on the enamel rather than a cone made of independent triangles.
    let p = Vec3::new(0., y - 0.062, 0.099);
    k.dowel(
        p - Vec3::Z * 0.098,
        p + Vec3::Z * 0.027,
        0.127,
        0.132,
        Vec3::from(BRASS),
    );
    k.hoop(p + Vec3::Z * 0.046, 0.12, 0.035, Vec3::from(GOLD));
    k.cabochon(
        p + Vec3::Z * 0.024,
        Vec3::new(0.116, 0.116, 0.064),
        Vec3::from(JADE),
    );
    let boss = p + Vec3::Z * 0.098;
    for i in 0..4 {
        let (s, c) = (TAU * i as f32 / 4.).sin_cos();
        let ray = Vec3::new(c, s, 0.);
        let edge = Vec3::Z.cross(ray) * 0.023;
        let tip = p + ray * 0.078 + Vec3::Z * 0.074;
        for sign in [-1., 1.] {
            let foot = boss + edge * sign - Vec3::Z * 0.011;
            let mut face = [boss, tip, foot];
            if sign < 0. {
                face.swap(1, 2);
            }
            k.face(
                &face.map(|q| q.to_array()),
                if sign > 0. { GOLD } else { BRASS },
            );
        }
    }
    tassels(k, y);
}

fn tassels(k: &mut Kit, y: f32) {
    // Suspension loops sit on the drooping vanes. One continuous
    // surface: the narrow gold edges follow the twist of the silk.
    for (i, len) in [0.923, 0.714, 0.556].into_iter().enumerate() {
        let x = 0.142 + i as f32 * 0.117;
        let origin = Vec3::new(-x, y - 0.105 + 0.071 * i as f32, -0.022);
        k.dowel(
            origin - Vec3::Z * 0.041,
            origin + Vec3::Z * 0.084,
            0.021,
            0.016,
            Vec3::from(BRASS),
        );
        let ribbon = |t: f32| {
            let a = t * 4.56 + i as f32;
            let centre =
                origin + Vec3::new(-t * (0.11 + 0.083 * a.sin()), -len * t, t * 0.087 * a.cos());
            let w = 0.034 + 0.016 * (t * 3.).sin();
            (centre, Vec3::new(w, 0., w * 0.61 * a.sin()))
        };
        k.linen(6, 16, |j, row| {
            let t = row as f32 / 16.;
            let (centre, width) = ribbon(t);
            let (u, rise, dye) = [
                (-1., 0., GOLD),
                (-0.84, 0.004, BRASS),
                (-0.70, 0.009, SHADE),
                (-0.08, 0.016, JADE),
                (0.72, -0.002, SHADE),
                (0.86, 0., BRASS),
                (1., 0.003, GOLD),
            ][j];
            let colour = match row {
                0 | 2 | 14 => GOLD,
                1 | 15 => BRASS,
                16 => RECESS,
                _ => dye,
            };
            (centre + width * u + Vec3::Z * rise, Vec3::from(colour))
        });
        let tip = ribbon(1.).0;
        k.turned(
            tip,
            9,
            &[
                (-0.101, 0.005, BRASS),
                (-0.064, 0.029, GOLD),
                (-0.048, 0.032, BRASS),
                (-0.016, 0.018, GOLD),
                (0.009, 0.022, RECESS),
            ],
        );
    }
}
