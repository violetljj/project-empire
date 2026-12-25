//! The sanctuary of the meridian. The votive cup in the old GLB remains
//! the foreground altar. Its setting is attached to that observed scene,
//! so an unknown site cannot be discovered from a silhouette or shadow.
use crate::architecture::{Joinery, Kit, surfaces};
use bevy::{
    prelude::*,
    world_serialization::{WorldAssetRoot, WorldInstanceReady},
};
use empire_client_core::BattlefieldMap;
use std::f32::consts::{FRAC_PI_4, TAU};

mod astrolabe;

type Dye = [f32; 3];
const GOLD: Dye = [0.79, 0.346, 0.063];
const PALE: Dye = [0.88, 0.686, 0.386];
const BRONZE: Dye = [0.375, 0.148, 0.043];
const JADE: Dye = [0.013, 0.105, 0.097];
const DEEP: Dye = [0.021, 0.075, 0.088];
const DARK: Dye = [0.112, 0.116, 0.111];
const ROCK: Dye = [0.342, 0.299, 0.216];
const LIME: Dye = [0.538, 0.459, 0.326];

pub(crate) fn install(app: &mut App) {
    app.add_observer(enshrine);
}

#[derive(Default)]
struct Vault {
    brass: Option<Handle<StandardMaterial>>,
    amber: Option<Handle<StandardMaterial>>,
    globe: Option<Handle<Mesh>>,
    sparks: Option<Handle<Mesh>>,
}

type Masonry<'w> = (
    ResMut<'w, Assets<Mesh>>,
    ResMut<'w, Assets<StandardMaterial>>,
    ResMut<'w, Assets<Image>>,
);

#[allow(clippy::too_many_arguments)] // Scene readiness needs both the local pose and shared building materials.
fn enshrine(
    ready: On<WorldInstanceReady>,
    mut commands: Commands,
    roots: Query<(&WorldAssetRoot, &ChildOf)>,
    poses: Query<&Transform>,
    field: Option<Res<BattlefieldMap>>,
    (mut meshes, mut mats, mut images): Masonry,
    mut joinery: ResMut<Joinery>,
    mut vault: Local<Vault>,
) {
    let Ok((scene, parent)) = roots.get(ready.entity) else {
        return;
    };
    if scene
        .0
        .path()
        .and_then(|p| p.path().file_name())
        .and_then(|s| s.to_str())
        != Some("v2_sacred_site.glb")
    {
        return;
    }
    let (Some(field), Ok(root)) = (field, poses.get(parent.parent())) else {
        return;
    };
    let yaw = Quat::from_rotation_y(FRAC_PI_4);
    let upright = Transform::from_rotation(root.rotation.inverse() * yaw);
    let at = root.translation;
    let stone = joinery
        .material
        .get_or_insert_with(|| mats.add(surfaces::material(&mut images)))
        .clone();
    let metal = vault
        .brass
        .get_or_insert_with(|| {
            let mats_swatch = mats
                .get(&stone)
                .map(|s| (s.base_color_texture.clone(), s.normal_map_texture.clone()))
                .unwrap_or_default();
            mats.add(StandardMaterial {
                metallic: 0.71,
                perceptual_roughness: 0.295,
                reflectance: 0.47,
                base_color_texture: mats_swatch.0,
                normal_map_texture: mats_swatch.1,
                double_sided: true,
                cull_mode: None,
                ..default()
            })
        })
        .clone();
    let amber = vault
        .amber
        .get_or_insert_with(|| {
            mats.add(StandardMaterial {
                emissive: LinearRgba::rgb(0.86, 0.135, 0.012),
                double_sided: true,
                cull_mode: None,
                ..default()
            })
        })
        .clone();
    let globe = vault.globe.get_or_insert_with(|| meshes.add(sun())).clone();
    let lamp = vault
        .sparks
        .get_or_insert_with(|| meshes.add(gems()))
        .clone();
    let mut stones = pavement(|v| {
        let w = at + yaw * v;
        let map = &field.document;
        if w.x < 0.
            || w.z < 0.
            || w.x >= map.width as f32
            || w.z >= map.height as f32
            || crate::battlefield::water_surface(map, w.x, w.z).is_some()
            || crate::battlefield::deck_height(map, w.x, w.z).is_some()
        {
            return None;
        }
        let h = crate::battlefield::ground_height(map, w.x, w.z) - at.y;
        (h.abs() < 0.37).then_some(h)
    });
    crate::architecture::patina::bake(&mut stones);
    debug!("meridian: site at {:.2},{:.2}", at.x, at.z);
    for (mesh, mat) in [(meshes.add(stones), stone), (globe, metal), (lamp, amber)] {
        commands.spawn((
            ChildOf(ready.entity),
            upright,
            Mesh3d(mesh),
            MeshMaterial3d(mat),
        ));
    }
}

fn mix(c: Dye, k: f32) -> Dye {
    c.map(|x| x * k)
}

fn point(r: f32, a: f32) -> Vec3 {
    Vec3::new(a.sin() * r, 0., a.cos() * r)
}

// Wide, broken apron: a stepped scallop on each axis and shadow in
// the mortar. Sample the corners individually so stones follow the earth.
fn pavement(ground: impl Fn(Vec3) -> Option<f32>) -> Mesh {
    let mut k = Kit::default();
    for (ring, (r, s, h, n)) in [
        (1.294, 1.51, 0.071, 32),
        (1.515, 1.69, 0.053, 32),
        (1.70, 2.04, 0.042, 40),
        (2.05, 2.30, 0.034, 48),
        (2.31, 2.64, 0.022, 48),
    ]
    .into_iter()
    .enumerate()
    {
        for i in 0..n {
            let key = (i * 13 + ring * 11) % 23;
            let cardinal = (i + n / 16) % (n / 4) < n / 8;
            if ring == 4 && (!cardinal || key < 7) || ring == 3 && !cardinal && key < 11 {
                continue;
            }
            let a = TAU * (i as f32 - 0.5) / n as f32 + 0.005;
            let b = TAU * (i as f32 + 0.5) / n as f32 - 0.005;
            let mut top = [point(r, a), point(s, a), point(s, b), point(r, b)];
            let mut ok = true;
            for p in &mut top {
                if let Some(y) = ground(*p) {
                    p.y = y + h;
                } else {
                    ok = false;
                    break;
                }
            }
            if !ok {
                continue;
            }
            let dye = match ring {
                0 if i % 4 == 0 => GOLD,
                0 => JADE,
                1 if i % 2 == 0 => LIME,
                1 => DARK,
                2 if i % 5 == 0 => PALE,
                _ => ROCK,
            };
            k.face(
                &top.map(|v| v.to_array()),
                mix(dye, 0.72 + key as f32 * 0.016),
            );
            for j in 0..4 {
                let (a, b) = (top[j], top[(j + 1) % 4]);
                k.face(
                    &[b, a, a - Vec3::Y * 0.144, b - Vec3::Y * 0.144].map(|p| p.to_array()),
                    mix(dye, 0.49),
                );
            }
            if ring == 2 {
                let mid = (top[0] + top[1] + top[2] + top[3]) * 0.25;
                let inset = top.map(|p| p.lerp(mid, 0.22) + Vec3::Y * 0.009);
                k.face(
                    &inset.map(|p| p.to_array()),
                    if i % 5 == 0 { BRONZE } else { DARK },
                );
                let star = std::array::from_fn::<_, 4, _>(|i| {
                    ((inset[i] + inset[(i + 1) % 4]) * 0.5 + Vec3::Y * 0.009).to_array()
                });
                k.face(&star, if i % 5 == 0 { GOLD } else { LIME });
            }
        }
    }
    for s in [-1., 1.] {
        for (x, z, h) in [(1.68, -0.62, 1.91), (1.88, 0.33, 0.44), (1.40, 1.25, 0.24)] {
            let p = Vec3::new(s * x, 0., z);
            if let Some(y) = ground(p) {
                column(&mut k, p + Vec3::Y * y, h, s);
            }
        }
    }
    for i in 0..9 {
        let a = (i as f32 - 4.) * 0.165;
        let at = Vec3::new(1.63 * a.sin(), 0., -1.63 * a.cos());
        if let Some(h) = ground(at) {
            for j in 0..(if i == 0 || i == 8 { 5 } else { 2 }) {
                k.boxed(
                    [at.x, h + 0.085 + j as f32 * 0.19, at.z],
                    [0.28, 0.185, 0.34],
                    mix(ROCK, 0.72 + (i % 4) as f32 * 0.073),
                );
            }
        }
    }
    k.finish()
}

fn column(k: &mut Kit, at: Vec3, h: f32, s: f32) {
    let [x, y, z] = at.to_array();
    for (rise, r, b, dye) in [
        (-0.245, 0.32, 0.36, DARK),
        (0.115, 0.296, 0.058, LIME),
        (0.173, 0.26, 0.061, BRONZE),
        (0.234, 0.224, 0.085, ROCK),
    ] {
        k.drum([x, y + rise, z], r, r * 0.994, b, 8, dye);
    }
    let count = if h > 1. { 7 } else { 2 };
    let dz = h / count as f32;
    for j in 0..count {
        let a = y + 0.319 + j as f32 * dz;
        let r = 0.204 - j as f32 * 0.005;
        k.drum(
            [x, a, z],
            r,
            r - 0.003,
            dz - 0.006,
            12,
            mix(ROCK, 0.99 + 0.16 * (j % 3) as f32),
        );
        for i in 0..12 {
            let d = point(r, TAU * i as f32 / 12.);
            k.beam(
                [x + d.x, a, z + d.z],
                [x + d.x * 0.986, a + dz - 0.009, z + d.z * 0.986],
                0.022,
                0.021,
                LIME,
            );
        }
    }
    let top = y + h + 0.319;
    for (offset, r, b, dye) in [
        (-0.055, 0.224, 0.055, JADE),
        (0., 0.24, 0.046, GOLD),
        (0.046, 0.276, 0.083, ROCK),
        (0.129, 0.247, 0.048, BRONZE),
    ] {
        k.drum([x, top + offset, z], r, r * 1.035, b, 8, dye);
    }
    if h < 1. {
        k.dome([x, top + 0.175, z], 0.154, 0.115, 9, JADE);
        k.drum([x, top + 0.25, z], 0.079, 0., 0.164, 8, GOLD);
        return;
    }
    // Winged shrine capitals: individual repoussé feathers catch the low sun.
    for i in 0..7 {
        let t = i as f32 / 6.;
        let a = Vec3::new(x + s * (0.066 - t * 0.12), top + 0.18, z);
        let b = Vec3::new(x + s * (0.58 - t * 0.52), top + 0.76 - t * 0.28, z - 0.073);
        k.beam(
            a.to_array(),
            b.to_array(),
            0.084,
            0.088,
            if i % 2 == 0 { JADE } else { BRONZE },
        );
        k.beam(
            (a.lerp(b, 0.4) + Vec3::Z * 0.052).to_array(),
            (b + Vec3::Z * 0.052).to_array(),
            0.014,
            0.022,
            GOLD,
        );
    }
    k.drum([x, top + 0.16, z], 0.12, 0.044, 0.42, 9, GOLD);
}

use astrolabe::{gems, sun};

#[test]
fn open_forecourt_and_a_landmark_above_the_riders() {
    let paving = pavement(|_| Some(0.));
    let p = paving
        .attribute(Mesh::ATTRIBUTE_POSITION)
        .unwrap()
        .as_float3()
        .unwrap();
    assert!(
        p.iter()
            .all(|&[x, y, z]| x.is_finite() && (x.abs() > 0.90 || z < 0. || y < 0.10))
    );
    let globe = sun();
    assert!(
        globe
            .attribute(Mesh::ATTRIBUTE_POSITION)
            .unwrap()
            .as_float3()
            .unwrap()
            .iter()
            .any(|p| p[1] > 3.4)
    );
}
