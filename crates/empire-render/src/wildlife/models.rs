//! A small flipbook shared by every colony, built only for observed poses.
//! Feathers, bills and ear tips are cut to a silhouette, not texture cards.
use crate::architecture::Kit;
use bevy::prelude::*;
use std::{collections::HashMap, f32::consts::TAU};

mod flight;
mod mallard;
mod residents;
mod skin;

#[derive(Clone, Copy, Eq, Hash, PartialEq)]
pub(super) enum Species {
    Kite,
    Rook,
    Perched,
    Swift,
    Hare,
    Drake,
    Hen,
    Duckling,
    Copper,
    Blue,
}

#[derive(Default)]
pub(super) struct Book(HashMap<(Species, u8), Handle<Mesh>>);

impl Book {
    pub(super) fn get(
        &mut self,
        meshes: &mut Assets<Mesh>,
        species: Species,
        frame: u8,
    ) -> Handle<Mesh> {
        self.0
            .entry((species, frame))
            .or_insert_with(|| {
                let mut rig = Rig::default();
                let phase = frame as f32 * TAU / 12.;
                match species {
                    Species::Kite | Species::Rook | Species::Swift => {
                        flight::soar(&mut rig, species, phase)
                    }
                    Species::Perched => flight::rook(&mut rig, phase),
                    Species::Copper | Species::Blue => flight::butterfly(&mut rig, species, phase),
                    Species::Hare => return meshes.add(residents::hare(frame)),
                    _ => return meshes.add(mallard::swim(species, frame)),
                }
                let mut mesh = rig.0.finish();
                crate::architecture::relief::polish(&mut mesh, true);
                meshes.add(mesh)
            })
            .clone()
    }
}

type Dye = [f32; 3];
const DARK: Dye = [0.011, 0.007, 0.005];
const CREAM: Dye = [0.93, 0.86, 0.71];

#[cfg(test)]
#[test]
fn every_hinge_pose_has_a_finite_surface_and_a_shared_handle() {
    use bevy::mesh::VertexAttributeValues;
    let mut meshes = Assets::<Mesh>::default();
    let mut book = Book::default();
    for species in [
        Species::Kite,
        Species::Rook,
        Species::Perched,
        Species::Swift,
        Species::Hare,
        Species::Drake,
        Species::Hen,
        Species::Duckling,
        Species::Copper,
        Species::Blue,
    ] {
        for frame in 0..12 {
            let id = book.get(&mut meshes, species, frame);
            assert_eq!(id, book.get(&mut meshes, species, frame));
            let Some(mesh) = meshes.get(&id) else {
                panic!("missing body")
            };
            for attrib in [Mesh::ATTRIBUTE_POSITION, Mesh::ATTRIBUTE_NORMAL] {
                let Some(VertexAttributeValues::Float32x3(a)) = mesh.attribute(attrib) else {
                    panic!("missing coordinates")
                };
                assert!(a.len() >= 30 && a.iter().flatten().all(|v| v.is_finite()));
            }
        }
    }
}

#[derive(Default)]
struct Rig(Kit);

impl Rig {
    fn panel<const N: usize>(&mut self, points: [Vec3; N], dye: Dye) {
        self.0.face(&points.map(|p| p.to_array()), dye);
    }

    // A tapered spindle with a long trailing end. Broad axis is local X;
    // for a transverse hinge its section rotates to the bird's sagittal plane.
    fn spindle(&mut self, a: Vec3, b: Vec3, width: f32, depth: f32, dye: Dye) {
        let axis = (b - a).normalize_or_zero();
        let basis = if axis.x.abs() < 0.93 {
            Vec3::X
        } else {
            Vec3::Z
        };
        let v = axis.cross(basis).normalize_or_zero();
        let u = v.cross(axis);
        // Rounded leading end and tapered trailing edge, replacing the
        // old pair of cones. The ventral surface is darker than the back.
        const N: usize = 12;
        let mut last = [a; N];
        for (fraction, radius) in [
            (0.045, 0.485),
            (0.131, 0.807),
            (0.30, 0.991),
            (0.455, 1.),
            (0.611, 0.913),
            (0.796, 0.689),
            (0.92, 0.382),
            (0.984, 0.158),
            (1., 0.),
        ] {
            let centre = a.lerp(b, fraction);
            let ring: [Vec3; N] = std::array::from_fn(|i| {
                let (s, c) = (TAU * i as f32 / N as f32).sin_cos();
                centre + (u * (width * c) + v * (depth * s)) * radius
            });
            for i in 0..N {
                let j = (i + 1) % N;
                let side = (ring[i] - centre).normalize_or_zero();
                let tone = dye.map(|v| v * (0.93 + side.y * 0.113));
                self.panel([last[i], last[j], ring[j], ring[i]], tone);
            }
            last = ring;
        }
    }

    fn bead(&mut self, p: Vec3, radius: f32, dye: Dye) {
        self.spindle(
            p - Vec3::Z * radius,
            p + Vec3::Z * radius,
            radius,
            radius,
            dye,
        );
    }
}
