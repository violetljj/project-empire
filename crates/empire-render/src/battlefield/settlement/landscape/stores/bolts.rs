//! Soft bales on the guild and market sill. The twill binding is a
//! course of the wrapper itself, not two blocks clipping a box.
use super::{MeshBuilder, Rack, grain};
use bevy::prelude::*;

// Around the bolt, looking along its length. A full shoulder, a firm
// underside and the narrow lip where the two edges wrap over the face.
const SECTION: [(f32, f32); 16] = [
    (1., 0.),
    (0.97, -0.63),
    (0.86, -0.86),
    (0.63, -0.978),
    (0.01, -1.),
    (-0.70, -0.955),
    (-0.94, -0.81),
    (-1., -0.59),
    (-1., 0.),
    (-1., 0.62),
    (-0.934, 0.84),
    (-0.68, 0.977),
    (-0.19, 1.),
    (0.13, 0.982),
    (0.63, 0.963),
    (0.91, 0.77),
];

// Fraction of length, pull towards the centre, value. The belt is
// recessed at both edges with a slightly burnished high point.
const CUT: [(f32, f32, f32); 13] = [
    (-1., 0.145, 0.79),
    (-0.947, 0.032, 1.05),
    (-0.849, 0., 0.99),
    (-0.678, 0.05, 0.91),
    (-0.655, 0.093, 0.63),
    (-0.635, 0.065, 0.87),
    (-0.548, 0.065, 1.17),
    (-0.525, 0.092, 0.55),
    (-0.502, 0.05, 0.91),
    (-0.306, 0.014, 0.99),
    (-0.075, 0., 1.04),
    (0.189, 0.004, 0.975),
    (0.323, 0.012, 1.025),
];

const COLUMNS: usize = CUT.len() + 9; // mirror the bound end, not the bulge

fn column(j: usize) -> (f32, f32, f32) {
    if j < CUT.len() {
        return CUT[j];
    }
    let (x, pinch, gain) = CUT[COLUMNS - 1 - j];
    (-x, pinch, gain)
}

struct Parcel {
    at: Vec3,
    half: f32,
    dye: Vec3,
    tie: Vec3,
    seed: u32,
}

impl Parcel {
    fn wrap(&self, rack: &Rack, i: usize, j: usize) -> (Vec3, Vec3) {
        let (x, pinch, gain) = column(j);
        let (y, z) = SECTION[i];
        let cord = (0.52..0.66).contains(&x.abs());
        let pucker = grain(self.seed, (i * 31 + j) as u32) - 0.5;
        let roll = 1. - pinch + if cord { 0. } else { 0.039 * pucker };
        // Keep the underside on its support. The weight of the top bale
        // compresses the two underneath; the belts leave a small groove.
        let height = y * 0.139 * if y < 0. { 1. } else { roll };
        let fore = roll * z * 0.176 + y * 0.006;
        let at = self.at + rack.across * (x * self.half) + rack.out * fore + Vec3::Y * height;
        let pigment = if cord { self.tie } else { self.dye };
        let shade = 0.895 + 0.14 * y + 0.078 * pucker;
        let seam = match i {
            12 if !cord => 0.76,
            13 if !cord => 1.105,
            _ => 1.,
        };
        (at, pigment * (gain * shade * seam))
    }

    fn bind(&self, rack: &Rack, mesh: &mut MeshBuilder) {
        mesh.surface::<16>(COLUMNS, true, None, |i, j| self.wrap(rack, i, j));
        // The exposed ends turn back on themselves. Sink a pair of
        // triangular folds towards a dark seam without overlaying planes.
        for (side, col) in [(-1., 0), (1., COLUMNS - 1)] {
            let middle = self.at + rack.across * (self.half * 0.965 * side);
            let edge = |i: usize| {
                let p = self.wrap(rack, i, col).0;
                let ridge = if i % 4 == 2 { 0.019 } else { 0.009 };
                let crease = middle.lerp(p, 0.66) + rack.across * (ridge * side);
                (p, crease)
            };
            for (i, &(height, _)) in SECTION.iter().enumerate() {
                let next = (i + 1) % SECTION.len();
                let (a, b) = if side > 0. { (next, i) } else { (i, next) };
                let (p, r) = edge(a);
                let (q, s) = edge(b);
                let dye = self.dye * (0.89 + 0.13 * height);
                mesh.quad(p, q, s, r, dye);
                mesh.tri(middle, r, s, dye * if i % 4 < 2 { 0.93 } else { 0.79 });
            }
        }
    }
}

impl Rack {
    pub(super) fn bundles(&self, mesh: &mut MeshBuilder) {
        let flax = Vec3::new(0.819, 0.69, 0.49);
        let russet = Vec3::new(0.521, 0.261, 0.109);
        let woad = Vec3::new(0.29, 0.426, 0.476);
        for (i, (x, y, half, textile, tie)) in [
            (-0.265, 0.119, 0.29, flax * 0.93, woad),
            (0.306, 0.119, 0.254, Vec3::new(0.665, 0.526, 0.36), russet),
            (-0.091, 0.395, 0.26, Vec3::new(0.897, 0.817, 0.638), russet),
        ]
        .into_iter()
        .enumerate()
        {
            let k = grain(self.seed, i as u32);
            Parcel {
                at: self.at(x, y, -0.041 + 0.073 * k),
                half,
                dye: textile * (0.94 + 0.115 * k),
                tie,
                seed: self.seed ^ (i as u32 * 71),
            }
            .bind(self, mesh);
        }
    }
}

#[test]
fn stacked_bolts_stay_inside_the_surveyed_sill_and_close_both_ends() {
    for seed in [0, 301, 8231, 643723, u32::MAX] {
        let rack = Rack {
            origin: Vec3::ZERO,
            across: Vec3::X,
            out: Vec3::Z,
            seed,
        };
        let mut m = MeshBuilder::default();
        rack.bundles(&mut m);
        assert!(!m.points.is_empty());
        assert!(
            m.points
                .iter()
                .all(|&[x, y, z]| x.abs() < 0.58 && z.abs() < 0.23 && (-0.022..0.54).contains(&y))
        );
        for &[a, b, c] in m.indices.as_chunks::<3>().0 {
            let [p, q, r] = [a, b, c].map(|k| Vec3::from(m.points[k as usize]));
            let n = (q - p).cross(r - p);
            assert!(n.length_squared() > 1e-13);
        }
        let crown = Vec3::from(m.normals[16 * 10]);
        assert!(crown.y > 0.89);
    }
}
