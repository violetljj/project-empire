//! Hand-forged running fittings. No second throwing beam, wheel, barrel
//! or ram: those remain in the original culture's VAT.
use super::{Kit, Part, crew};
use bevy::prelude::*;
use std::f32::consts::TAU;

const BLACK: [f32; 3] = [0.046, 0.040, 0.035];
const OAK: [f32; 3] = [0.206, 0.090, 0.031];
const ASH: [f32; 3] = [0.435, 0.221, 0.082];
const IRON: [f32; 3] = [0.088, 0.098, 0.118];
const BRONZE: [f32; 3] = [0.469, 0.292, 0.091];
const ROPE: [f32; 3] = [0.415, 0.313, 0.181];

fn ring(k: &mut Kit, center: Vec3, r: f32, z: f32, thickness: f32, c: [f32; 3]) {
    let at = |i: usize| {
        let (s, b) = (i as f32 * TAU / 16.).sin_cos();
        (center + Vec3::new(s * r, b * r, z)).to_array()
    };
    for i in 0..16 {
        k.beam(at(i), at(i + 1), thickness, thickness, c);
    }
}

// Local Z is the hub axle. Hands close at the outer end of the peg.
fn windlass(k: &mut Kit) {
    for r in [0.058, 0.080] {
        ring(k, Vec3::ZERO, r, 0., 0.014, OAK);
    }
    for i in 0..8 {
        let (s, c) = (TAU * i as f32 / 8.).sin_cos();
        k.beam([0., 0., 0.], [c * 0.084, s * 0.084, 0.], 0.016, 0.022, ASH);
        k.beam(
            [c * 0.079, s * 0.079, -0.012],
            [c * 0.079, s * 0.079, 0.012],
            0.010,
            0.010,
            BRONZE,
        );
    }
    k.beam([0., 0., -0.022], [0., 0., 0.107], 0.035, 0.035, IRON);
    for i in 0..4 {
        ring(k, Vec3::ZERO, 0.033, 0.023 + 0.013 * i as f32, 0.013, ROPE);
    }
    k.beam(
        [0.069, 0., -0.053],
        [0.069, 0., 0.009],
        0.019,
        0.019,
        BRONZE,
    );
}

fn outrigger(k: &mut Kit) {
    k.beam([0., 0., 0.], [0., 0., 0.398], 0.041, 0.055, OAK);
    k.beam([0., 0.024, 0.035], [0., 0.024, 0.33], 0.010, 0.044, ASH);
    for z in [0.025, 0.075, 0.292, 0.365] {
        k.boxed([0., 0., z], [0.067, 0.060, 0.022], IRON);
        k.drum([0., 0.029, z], 0.009, 0.009, 0.009, 7, BRONZE);
    }
    k.drum([0., -0.041, 0.], 0.041, 0.043, 0.082, 8, BLACK);
    k.drum([0., 0.041, 0.], 0.027, 0.024, 0.013, 8, BRONZE);
    k.boxed([0., -0.011, 0.40], [0.101, 0.063, 0.047], IRON);
    k.boxed([0., -0.011, 0.421], [0.114, 0.074, 0.012], BLACK);
}

fn shelf(k: &mut Kit, shot: bool) {
    k.boxed([0., 0., 0.], [0.352, 0.023, 0.165], OAK);
    for s in [-1., 1.] {
        k.beam(
            [0.14 * s, -0.006, 0.16],
            [0.14 * s, -0.012, -0.066],
            0.031,
            0.031,
            ASH,
        );
        k.beam(
            [0.162 * s, -0.011, 0.064],
            [0.162 * s, 0.056, 0.064],
            0.022,
            0.022,
            IRON,
        );
        k.boxed([0., 0.028, 0.075 * s], [0.36, 0.039, 0.018], ASH);
    }
    for i in -1..=1 {
        let x = i as f32 * 0.098;
        if shot {
            k.drum([x, 0.013, 0.], 0.024, 0.045, 0.036, 8, BLACK);
            k.dome([x, 0.049, 0.], 0.045, 0.047, 8, IRON);
        } else {
            k.drum([x, 0.013, 0.], 0.038, 0.046, 0.047, 7, [0.22, 0.185, 0.137]);
            k.dome([x, 0.060, 0.], 0.046, 0.033, 7, [0.339, 0.309, 0.249]);
        }
        for s in [-1., 1.] {
            k.beam([x, 0.03, 0.079 * s], [x, 0.098, 0.], 0.009, 0.009, ROPE);
        }
    }
}

fn quiver(k: &mut Kit) {
    for i in 0..4 {
        let x = i as f32 * 0.023;
        k.beam([x, 0., -0.142], [x, 0., 0.166], 0.014, 0.014, ASH);
        k.beam([x, 0., 0.157], [x, 0., 0.213], 0.019, 0.019, IRON);
        k.beam([x, 0.014, -0.14], [x, 0.006, -0.084], 0.012, 0.017, ROPE);
    }
    for z in [-0.064, 0.088] {
        k.boxed([0.033, 0., z], [0.11, 0.045, 0.023], IRON);
    }
}

// Kit keeps planar UVs by splitting a corner once per incident face.
// Weld the lighting, not the topology: leave fittings and folds with a
// small hard shoulder rather than melting them into the skin.
fn tailor(mesh: &mut Mesh) {
    use bevy::mesh::VertexAttributeValues::{Float32x3, Float32x4};
    use std::collections::HashMap;
    let (Some(Float32x3(points)), Some(Float32x3(normals))) = (
        mesh.attribute(Mesh::ATTRIBUTE_POSITION),
        mesh.attribute(Mesh::ATTRIBUTE_NORMAL),
    ) else {
        return;
    };
    let mut seams = HashMap::with_capacity(points.len() / 3);
    let keys: Vec<_> = points
        .iter()
        .zip(normals)
        .map(|(p, n)| {
            let key = p.map(|x| (x * 8000.).round() as i32);
            *seams.entry(key).or_insert(Vec3::ZERO) += Vec3::from(*n);
            key
        })
        .collect();
    if let Some(Float32x3(ns)) = mesh.attribute_mut(Mesh::ATTRIBUTE_NORMAL) {
        for (n, key) in ns.iter_mut().zip(&keys) {
            let old = Vec3::from(*n);
            let shared = seams[key].normalize_or(old);
            if shared.dot(old) > 0.52 {
                *n = old.lerp(shared, 0.82).normalize_or(old).to_array();
            }
        }
    }
    if let Some(Float32x4(cs)) = mesh.attribute_mut(Mesh::ATTRIBUTE_COLOR) {
        for (c, [_, y, _]) in cs.iter_mut().zip(keys) {
            let y = y as f32 / 8000.;
            // Leather and coarse cloth darken toward the ground; kettle
            // brim and collar screen the cheeks and the base of the neck.
            let grime = 0.25 * (1. - y / 0.19).max(0.);
            let shade = 0.31 * (1. - ((y - 0.546) / 0.048).abs()).max(0.);
            c[0] *= 1. - grime * 0.64 - shade;
            c[1] *= 1. - grime * 0.87 - shade;
            c[2] *= 1. - grime - shade;
        }
    }
}

pub(super) fn build(part: Part) -> Mesh {
    let mut k = Kit::default();
    match part {
        Part::Man(job, frame, mate) => crew::build(&mut k, job, frame, mate),
        Part::Windlass => windlass(&mut k),
        Part::Leg => outrigger(&mut k),
        Part::Tray(shot) => shelf(&mut k, shot),
        Part::Quiver => quiver(&mut k),
        Part::Flare => return super::powder::cloud(true),
        Part::Smoke => return super::powder::cloud(false),
    }
    let mut mesh = k.finish();
    if matches!(part, Part::Man(..)) {
        tailor(&mut mesh);
    }
    mesh
}
