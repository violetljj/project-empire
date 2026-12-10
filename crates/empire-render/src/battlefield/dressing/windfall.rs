//! A split, tapering windfall. Bark furrows, moss, branch stubs and end grain share
//! a vertex-painted PBR primitive; the forest needs only one mesh and one material.
use bevy::asset::RenderAssetUsages;
use bevy::mesh::PrimitiveTopology;
use bevy::prelude::*;
use std::f32::consts::TAU;

const SIDES: usize = 16;
type Ring = [Vec3; SIDES];

#[derive(Default)]
struct Timber {
    positions: Vec<[f32; 3]>,
    colours: Vec<[f32; 4]>,
}

impl Timber {
    fn face(&mut self, points: [Vec3; 3], rgb: Vec3) {
        self.positions.extend(points.map(|p| p.to_array()));
        self.colours.extend([rgb.extend(1.0).to_array(); 3]);
    }

    fn cut(&mut self, centre: Vec3, rim: Ring, near: bool) {
        let mut outer = rim;
        // Bark edge, pale sapwood and darker rings stepping in to an eccentric heart.
        for (radius, colour) in [
            (0.83, Vec3::new(0.066, 0.032, 0.017)),
            (0.66, Vec3::new(0.39, 0.23, 0.10)),
            (0.58, Vec3::new(0.21, 0.11, 0.05)),
            (0.25, Vec3::new(0.30, 0.15, 0.062)),
        ] {
            let inner = rim.map(|p| centre.lerp(p, radius));
            for i in 0..SIDES {
                let j = (i + 1) % SIDES;
                let (a, b) = if near { (j, i) } else { (i, j) };
                self.face([outer[a], outer[b], inner[b]], colour);
                self.face([outer[a], inner[b], inner[a]], colour);
            }
            outer = inner;
        }
        for i in 0..SIDES {
            let j = (i + 1) % SIDES;
            let (a, b) = if near { (j, i) } else { (i, j) };
            self.face([centre, outer[a], outer[b]], Vec3::new(0.14, 0.063, 0.029));
        }
    }

    fn limb(&mut self, start: Vec3, end: Vec3, radius: f32, taper: f32) {
        let axis = (end - start).normalize();
        let u = Vec3::Y.cross(axis).normalize();
        let v = axis.cross(u);
        let mut prev = [Vec3::ZERO; SIDES];
        for (k, t) in [0.0, 0.11, 0.40, 0.72, 0.91, 1.0].into_iter().enumerate() {
            let centre = start.lerp(end, t) + u * ((TAU * t).sin() * 0.13 * radius);
            let girth = radius * (1.0 - taper * t) * if k == 0 { 1.11 } else { 1.0 };
            let ring: Ring = std::array::from_fn(|i| {
                let a = TAU * i as f32 / SIDES as f32 + 0.16 * t;
                let ridge = if i.is_multiple_of(2) { 1.03 } else { 0.92 };
                let r = girth * (ridge + 0.075 * (a * 3.0 + t).cos());
                let split = match k {
                    0 => -0.12 * (a * 2.0).sin(),
                    5 => 0.48 * (a * 5.0).sin() + 0.18 * a.cos(),
                    _ => 0.0,
                };
                centre + (u * a.cos() + v * a.sin()) * r + axis * (girth * split)
            });
            if k == 0 {
                self.cut(centre, ring, true);
            } else {
                for i in 0..SIDES {
                    let j = (i + 1) % SIDES;
                    let light = 0.91 + 0.29 * (3.7 * i as f32 + 0.85 * t).cos();
                    let bark = if (2..=5).contains(&i) && !(i + k).is_multiple_of(4) {
                        Vec3::new(0.077, 0.091, 0.032)
                    } else {
                        Vec3::new(0.086, 0.044, 0.025)
                    };
                    self.face([prev[i], prev[j], ring[j]], bark * light);
                    self.face([prev[i], ring[j], ring[i]], bark * (light * 0.94));
                }
            }
            prev = ring;
        }
        self.cut(end, prev, false);
    }
}

pub(super) fn mesh() -> Mesh {
    let mut timber = Timber::default();
    timber.limb(Vec3::new(0.0, 0.0, -0.52), Vec3::new(0.0, -0.015, 0.52), 0.136, 0.26);
    timber.limb(Vec3::new(0.0, 0.05, -0.19), Vec3::new(0.146, 0.264, -0.08), 0.062, 0.46);
    timber.limb(
        Vec3::new(-0.03, 0.02, 0.18),
        Vec3::new(-0.224, 0.112, 0.31),
        0.047,
        0.42,
    );
    let mut mesh = Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD)
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, timber.positions)
        .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, timber.colours);
    mesh.compute_flat_normals();
    mesh
}
