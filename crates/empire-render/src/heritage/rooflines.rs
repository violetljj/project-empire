//! A distant reader sees the skyline before the plaque. Fit a different
//! roof lantern, air vent or ridge carving to each council house.
//! No extra flags: the existing claim standard remains the ownership cue.
use super::{Tradition, foundry::*, hoop, metalwork::sweep, polish};
use crate::architecture::Site;
use bevy::prelude::*;
use std::f32::consts::TAU;

pub(super) fn seat(mesh: &Mesh, style: Tradition, ford: bool) -> Option<Transform> {
    let site = Site::survey(mesh, "")?;
    // Horizontal positions come from the actual bays of the three roof
    // stages. In the Ford the high tower takes over the east end at an
    // oath, so the bell moves west along the same transverse ridge.
    let (x, z) = match style {
        Tradition::Aegis if !ford => (-0.60, -0.30),
        Tradition::Aegis if site.h > 4.4 => (-0.39, -0.875),
        Tradition::Aegis => (0.44, -0.875),
        Tradition::North => (0., -0.18),
        Tradition::Jade => (0., -0.74),
        Tradition::Oasis => (0., -1.12),
        Tradition::Purple => (0., -0.69),
        Tradition::Sun => (0., -1.18),
        Tradition::Steppe => (0., -0.45),
        Tradition::Forge => (0., 0.31),
    };
    let y = site.roof(x, z);
    // Project after the frame has settled. Reject courtyard voids and
    // unsupported spires if an artist replaces the base building.
    if y < 1.2 || y < 0.44 * site.h {
        return None;
    }
    for (u, v) in [(-0.22, 0.), (0.22, 0.), (0., 0.17), (0., -0.17)] {
        if !(y - 0.48..=y + 0.26).contains(&site.roof(x + u, z + v)) {
            return None;
        }
    }
    Some(Transform::from_xyz(x, y, z))
}

pub(super) fn carve(style: Tradition) -> Mesh {
    let mut k = Casting::default();
    match style {
        Tradition::Aegis => bellcote(&mut k),
        Tradition::North => smoke_box(&mut k),
        Tradition::Jade => river_drakes(&mut k),
        Tradition::Oasis => wind_lantern(&mut k),
        Tradition::Purple => star_cage(&mut k),
        Tradition::Sun => sun_fan(&mut k),
        Tradition::Steppe => felt_crown(&mut k),
        Tradition::Forge => spark_trap(&mut k),
    }
    let mut mesh = k.finish();
    polish(&mut mesh, false);
    mesh
}

// Bell in an open four-post frame. The flare of the skirt and the band of
// negative space round it are deliberately wider than a single roof tile.
fn bellcote(k: &mut Casting) {
    // Bury the sill under both slopes, even after the curved tile caps
    // have raised the centre of the ridge. Counterflash each exposed cheek.
    k.boxed([0., -0.231, 0.], [0.61, 0.582, 0.51], BARK);
    for side in [-1., 1.] {
        let z = side * 0.259;
        k.boxed([0., -0.172, z], [0.557, 0.319, 0.022], SLATE);
        for x in [-0.265, 0., 0.265] {
            k.boxed([x, -0.168, z], [0.042, 0.381, 0.052], BARK.tint(1.65));
        }
        k.beam([-0.262, -0.256, z], [0., -0.048, z], 0.035, 0.049, BRONZE);
        k.beam([0.262, -0.256, z], [0., -0.048, z], 0.035, 0.049, BRONZE);
    }
    k.boxed([0., 0.032, 0.], [0.72, 0.064, 0.62], BRONZE);
    for x in [-0.262, 0.262] {
        for z in [-0.217, 0.217] {
            k.boxed([x, 0.33, z], [0.065, 0.58, 0.065], BARK.tint(1.8));
            k.boxed([x, 0.11, z], [0.088, 0.083, 0.088], GOLD.tint(0.78));
            k.beam([x, 0.36, z], [x * 0.4, 0.575, z], 0.041, 0.044, BARK);
        }
    }
    k.boxed([0., 0.584, 0.], [0.70, 0.073, 0.61], BARK);
    k.cut(GOLD, |kit, c| {
        kit.turned(
            Vec3::Y * 0.166,
            20,
            &[
                (0., 0.167, c),
                (0.025, 0.176, c),
                (0.048, 0.152, c),
                (0.092, 0.122, c),
                (0.184, 0.097, c),
                (0.254, 0.092, c),
                (0.287, 0.065, c),
                (0.291, 0.032, c),
                (0.417, 0.031, c),
            ],
        )
    });
    k.pin([0., 0.152, 0.], [0.04, 0.046, 0.04], BRONZE);
    k.taper(
        [0., 0.608, 0.],
        [0.855, 0.774],
        [0.813, 0.732],
        0.041,
        GOLD.tint(0.77),
    );
    // Two courses of overlapping, steep slate, capped with a weather arrow.
    k.taper([0., 0.649, 0.], [0.83, 0.75], [0.53, 0.48], 0.122, BLUE);
    k.taper(
        [0., 0.755, 0.],
        [0.58, 0.53],
        [0.10, 0.096],
        0.275,
        BLUE.tint(1.34),
    );
    for x in [-1., 1.] {
        for z in [-1., 1.] {
            k.beam(
                [0.274 * x, 0.77, 0.248 * z],
                [0.047 * x, 1.031, 0.045 * z],
                0.024,
                0.024,
                BRONZE,
            );
        }
    }
    k.drum([0., 1.018, 0.], 0.035, 0.014, 0.254, 8, GOLD);
    k.pin([0., 1.058, 0.], [0.061; 3], GOLD);
    k.beam([-0.25, 1.207, 0.], [0.20, 1.207, 0.], 0.024, 0.025, GOLD);
    for sign in [-1., 1.] {
        k.beam(
            [-0.178, 1.207, 0.],
            [-0.279, 1.207 + 0.055 * sign, 0.],
            0.043,
            0.028,
            GOLD,
        );
        k.beam(
            [0.25, 1.207, 0.],
            [0.128, 1.207 + 0.046 * sign, 0.],
            0.029,
            0.027,
            GOLD,
        );
    }
}

fn smoke_box(k: &mut Casting) {
    k.boxed([0., -0.102, 0.], [0.52, 0.636, 0.85], BARK);
    k.boxed([0., 0.17, 0.], [0.558, 0.25, 0.866], IRON.tint(0.53));
    for i in 0..3 {
        k.taper(
            [0., 0.063 + i as f32 * 0.085, 0.],
            [0.671, 0.942],
            [0.557, 0.857],
            0.055,
            BARK.tint(2.25),
        );
    }
    k.taper(
        [0., 0.293, 0.],
        [0.871, 1.128],
        [0.06, 1.128],
        0.332,
        SLATE.tint(0.74),
    );
    k.boxed([0., 0.617, 0.], [0.09, 0.10, 1.16], BRONZE);
    for s in [-1., 1.] {
        let z = s * 0.564;
        for d in [-1., 1.] {
            k.beam(
                [-d * 0.408, 0.296, z],
                [0.166 * d, 0.793, z],
                0.062,
                0.07,
                BARK.tint(1.88),
            );
            k.pin([0.166 * d, 0.793, z], [0.051; 3], GOLD);
        }
        k.pin([0., 0.462, z], [0.099, 0.099, 0.028], BRONZE);
    }
}

fn river_drakes(k: &mut Casting) {
    k.taper([0., -0.173, 0.], [1.16, 0.236], [1.07, 0.157], 0.249, JADE);
    k.boxed([0., 0.076, 0.], [1.09, 0.038, 0.165], GOLD);
    k.drum([0., 0.092, 0.], 0.12, 0.059, 0.149, 12, RED);
    k.pin([0., 0.302, 0.], [0.121; 3], GOLD);
    for s in [-1., 1.] {
        // Mirrored glazed tails roll up and away from the pearl.
        sweep(
            k,
            [
                [s * 0.186, 0.084, 0.],
                [s * 0.274, 0.14, 0.],
                [s * 0.39, 0.16, 0.],
                [s * 0.53, 0.23, 0.],
                [s * 0.608, 0.341, 0.],
                [s * 0.614, 0.45, 0.],
                [s * 0.56, 0.529, 0.],
                [s * 0.50, 0.545, 0.],
            ],
            [0.078, 0.11, 0.118, 0.095, 0.073, 0.047, 0.033, 0.009],
            Vec3::Z,
            JADE.tint(1.28),
        );
        k.pin([s * 0.321, 0.188, 0.106], [0.043; 3], GOLD);
        k.beam(
            [s * 0.381, 0.114, 0.],
            [s * 0.706, 0.312, 0.],
            0.036,
            0.053,
            GOLD,
        );
    }
}

fn wind_lantern(k: &mut Casting) {
    k.drum([0., -0.269, 0.], 0.308, 0.245, 0.305, 12, MARBLE);
    k.drum([0., 0.024, 0.], 0.286, 0.29, 0.044, 12, POOL);
    for i in 0..8 {
        let (a, b) = (TAU * i as f32 / 8.).sin_cos();
        k.drum(
            [a * 0.216, 0.059, b * 0.216],
            0.032,
            0.025,
            0.308,
            8,
            MARBLE,
        );
    }
    k.drum([0., 0.349, 0.], 0.263, 0.319, 0.044, 12, GOLD);
    k.dome([0., 0.391, 0.], 0.286, 0.242, 16, POOL);
    k.drum([0., 0.611, 0.], 0.073, 0.009, 0.24, 10, GOLD);
    k.pin([0., 0.709, 0.], [0.057; 3], GOLD);
}

fn star_cage(k: &mut Casting) {
    k.drum([0., -0.401, 0.], 0.236, 0.138, 0.35, 12, BRONZE);
    k.drum([0., -0.052, 0.], 0.161, 0.059, 0.134, 12, GOLD);
    k.pin([0., 0.114, 0.], [0.093; 3], BLUE);
    for yaw in [0., TAU * 0.25] {
        k.cut(GOLD, |kit, c| {
            kit.bezel(
                Vec3::Y * 0.394,
                Quat::from_rotation_y(yaw),
                0.239,
                Vec2::splat(0.037),
                c.into(),
            )
        });
    }
    k.drum([0., 0.13, 0.], 0.023, 0.018, 0.523, 10, GOLD);
    k.pin([0., 0.394, 0.], [0.099, 0.141, 0.099], POOL);
    k.drum([0., 0.628, 0.], 0.051, 0.003, 0.211, 10, GOLD);
}

fn sun_fan(k: &mut Casting) {
    k.boxed([0., 0.064, 0.], [0.87, 0.26, 0.272], ASH);
    k.boxed([0., 0.194, 0.], [0.938, 0.063, 0.328], JADE);
    k.boxed([0., 0.256, 0.], [0.61, 0.096, 0.232], RED);
    for i in -3i32..=3 {
        let turn = i as f32 * 0.328;
        let axis = Vec3::new(turn.sin(), turn.cos(), 0.);
        let hub = Vec3::Y * 0.42;
        let end = hub + axis * (0.615 - 0.044 * i.abs() as f32);
        let dye = if i % 2 == 0 { JADE } else { RED };
        k.beam(
            (hub + axis * 0.128).to_array(),
            (end - axis * 0.052).to_array(),
            0.107,
            0.116,
            dye,
        );
        k.beam(
            (end - axis * 0.058).to_array(),
            end.to_array(),
            0.124,
            0.132,
            GOLD,
        );
    }
    hoop(k, 0.42, 0.118, 0.242, 0.214, BRONZE);
    hoop(k, 0.42, 0.151, 0.196, 0.045, GOLD);
    k.pin([0., 0.118, 0.], [0.134, 0.134, 0.071], POOL);
}

fn felt_crown(k: &mut Casting) {
    k.drum([0., -0.347, 0.], 0.398, 0.284, 0.343, 16, MARBLE);
    k.drum([0., -0.006, 0.], 0.301, 0.33, 0.068, 16, POOL);
    k.drum([0., 0.06, 0.], 0.33, 0.317, 0.037, 16, GOLD);
    for i in 0..10 {
        let (a, b) = (i as f32 * TAU / 10.).sin_cos();
        k.beam(
            [a * 0.284, 0.09, b * 0.284],
            [a * 0.079, 0.361, b * 0.079],
            0.033,
            0.039,
            BARK.tint(2.5),
        );
    }
    k.drum([0., 0.312, 0.], 0.146, 0.082, 0.145, 12, JADE);
    k.pin([0., 0.475, 0.], [0.074, 0.113, 0.074], GOLD);
}

fn spark_trap(k: &mut Casting) {
    k.drum([0., -0.483, 0.], 0.224, 0.206, 0.614, 8, IRON);
    k.drum([0., 0.068, 0.], 0.226, 0.274, 0.085, 8, BRONZE);
    k.drum([0., 0.152, 0.], 0.206, 0.237, 0.305, 8, IRON.tint(0.39));
    for i in 0..3 {
        k.drum(
            [0., 0.212 + 0.093 * i as f32, 0.],
            0.241,
            0.211,
            0.054,
            8,
            PATINA,
        );
    }
    for i in 0..6 {
        let (a, b) = (i as f32 * TAU / 6.).sin_cos();
        k.beam(
            [a * 0.21, 0.081, b * 0.21],
            [a * 0.277, 0.495, b * 0.277],
            0.041,
            0.044,
            BRONZE.tint(1.63),
        );
    }
    k.drum([0., 0.437, 0.], 0.247, 0.351, 0.048, 10, BRONZE);
    k.drum([0., 0.485, 0.], 0.353, 0.109, 0.193, 10, PATINA);
    k.drum([0., 0.663, 0.], 0.121, 0.127, 0.041, 10, GOLD);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn crowns_straddle_the_roof_and_keep_the_gate_clear() {
        for tradition in [
            Tradition::Aegis,
            Tradition::North,
            Tradition::Jade,
            Tradition::Oasis,
            Tradition::Purple,
            Tradition::Sun,
            Tradition::Steppe,
            Tradition::Forge,
        ] {
            let mesh = carve(tradition);
            let mut bounds = Vec2::new(f32::INFINITY, f32::NEG_INFINITY);
            for tri in mesh.triangles().expect("indexed lantern") {
                for p in tri.vertices {
                    assert!(p.is_finite() && p.x.abs() < 0.8 && p.z.abs() < 0.7);
                    bounds.x = bounds.x.min(p.y);
                    bounds.y = bounds.y.max(p.y);
                }
            }
            assert!(bounds.x < 0. && (0.4..1.35).contains(&bounds.y));
        }
        let podium = Mesh::from(Cuboid::new(4., 2., 4.));
        assert!(seat(&podium, Tradition::Aegis, true).is_none());
        let hall = Mesh::from(Cuboid::new(4., 6., 4.));
        let at = seat(&hall, Tradition::Aegis, true).expect("ridge on roof");
        assert!((at.translation.y - 3.).abs() < 1e-4);
        let spire = Mesh::from(Cuboid::new(0.15, 6., 4.));
        assert!(seat(&spire, Tradition::North, false).is_none());
    }
}
