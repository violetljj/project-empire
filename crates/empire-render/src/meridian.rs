//! The sanctuary of the meridian. The votive cup in the old GLB remains
//! the foreground altar. Its setting is attached to that observed scene,
//! so an unknown site cannot be discovered from a silhouette or shadow.
use crate::architecture::{Joinery, Kit, Stock, surfaces};
use bevy::{
    prelude::*,
    world_serialization::{WorldAssetRoot, WorldInstanceReady},
};
use empire_client_core::BattlefieldMap;
use std::f32::consts::{FRAC_PI_4, TAU};

mod astrolabe;
mod court;
use court::Court;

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
    app.add_observer(enshrine).add_systems(
        Update,
        fit.run_if(neighbourhood_changed)
            .before(crate::marks::colours::Hoist),
    );
}

#[derive(Component)]
pub(crate) struct Sanctuary {
    pub(crate) at: Vec3,
    upright: Transform,
    model: Transform,
}

#[derive(Component)]
pub(crate) struct Finished {
    // The control point stays at Sanctuary::at. This is only the local
    // socket in the actual casting, not a new world or minimap location.
    pub(crate) crown: Option<Vec3>,
    terrace: Entity,
    court: Court,
}

#[derive(Component)]
struct TradingHouse(Transform);

fn neighbourhood_changed(
    arrivals: Query<(), Changed<TradingHouse>>,
    mut shut: RemovedComponents<TradingHouse>,
    updates: Query<(), Changed<Sanctuary>>,
    mut gone: RemovedComponents<Sanctuary>,
) -> bool {
    let removed = gone.read().count() + shut.read().count();
    removed != 0 || !updates.is_empty() || !arrivals.is_empty()
}

#[derive(Default)]
struct Vault {
    amber: Option<Handle<StandardMaterial>>,
    globe: [Option<Handle<Mesh>>; 3],
    sparks: Option<Handle<Mesh>>,
}

type Masonry<'w> = (
    ResMut<'w, Assets<Mesh>>,
    ResMut<'w, Assets<StandardMaterial>>,
    ResMut<'w, Assets<Image>>,
);

fn enshrine(
    ready: On<WorldInstanceReady>,
    mut commands: Commands,
    roots: Query<(&WorldAssetRoot, &ChildOf)>,
    poses: Query<&Transform>,
) {
    let Ok((scene, parent)) = roots.get(ready.entity) else {
        return;
    };
    let Some(name) = scene
        .0
        .path()
        .and_then(|p| p.path().file_name())
        .and_then(|s| s.to_str())
    else {
        return;
    };
    let Ok(root) = poses.get(parent.parent()) else {
        return;
    };
    if matches!(name, "v2_neutral_market.glb" | "lot-neutral_market.glb") {
        commands.entity(ready.entity).insert(TradingHouse(*root));
    } else if name == "v2_sacred_site.glb"
        && let Ok(model) = poses.get(ready.entity)
    {
        commands.entity(ready.entity).insert(Sanctuary {
            at: root.translation,
            model: *model,
            upright: Transform::from_rotation(
                root.rotation.inverse() * Quat::from_rotation_y(FRAC_PI_4),
            ),
        });
    }
}

// Scene readiness can arrive on different frames. Refit both sides at
// discovery and removal, only rebuilding a terrace whose boundaries changed.
fn fit(
    mut commands: Commands,
    sites: Query<(Entity, &Sanctuary, Option<&Finished>)>,
    markets: Query<&TradingHouse>,
    field: Option<Res<BattlefieldMap>>,
    (mut meshes, mut mats, mut images): Masonry,
    mut joinery: ResMut<Joinery>,
    mut vault: Local<Vault>,
) {
    let Some(field) = field.filter(|_| !sites.is_empty()) else {
        return;
    };
    let yaw = Quat::from_rotation_y(FRAC_PI_4);
    let stone = joinery
        .material
        .get_or_insert_with(|| mats.add(surfaces::material(&mut images)))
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
    let lamp = vault
        .sparks
        .get_or_insert_with(|| meshes.add(gems()))
        .clone();
    for (scene, site, old) in &sites {
        let at = site.at;
        let court = Court::new(
            sites
                .iter()
                .filter(|(id, _, _)| *id != scene)
                .map(|(_, other, _)| (yaw.inverse() * (other.at - at)).xz()),
            at,
            yaw.inverse(),
            markets.iter().map(|m| &m.0),
        );
        if let Some(previous) = old {
            if previous.court == court {
                continue;
            }
            commands.entity(previous.terrace).despawn();
        }
        let cradle = court.cradle();
        let dial = match cradle {
            None => Dial::Sun,
            Some(frame) if frame.translation.x < 0. => Dial::Moon,
            Some(_) => Dial::Dawn,
        };
        let globe = vault.globe[dial as usize]
            .get_or_insert_with(|| meshes.add(instrument(dial)))
            .clone();
        let mut stones = pavement(&court, |v| {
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
        court.pier(&mut stones);
        astrolabe::censer(&mut stones);
        let plinth = court.plinth();
        let mut model = site.model;
        model.scale *= plinth;
        commands.entity(scene).insert(model);
        let mut stones = stones.finish();
        crate::architecture::patina::bake(&mut stones);
        let terrace = commands
            .spawn((
                ChildOf(scene),
                site.upright.with_scale(Vec3::ONE / plinth),
                Mesh3d(meshes.add(stones)),
                MeshMaterial3d(stone.clone()),
            ))
            .id();
        for (mesh, mat) in [(globe, stone.clone()), (lamp.clone(), amber.clone())] {
            commands.spawn((
                ChildOf(terrace),
                cradle.unwrap_or_default(),
                Mesh3d(mesh),
                MeshMaterial3d(mat),
            ));
        }
        commands.entity(scene).insert(Finished {
            terrace,
            court,
            crown: (dial == Dial::Sun).then(astrolabe::zenith),
        });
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
fn pavement(court: &Court, ground: impl Fn(Vec3) -> Option<f32>) -> Kit {
    let mut k = Kit::default();
    let compact = court.cradle().is_some();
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
            let wear = if ring == 4 {
                0.098
            } else if ring == 3 && !cardinal {
                0.036
            } else {
                0.
            };
            let left = s - wear * ((key * 17) % 11) as f32 * 0.1;
            let right = s - wear * ((key * 7 + 3) % 11) as f32 * 0.1;
            let mut top = [
                court.fan(r, a),
                court.fan(left, a),
                court.fan(right, b),
                court.fan(r, b),
            ];
            let mut ok = true;
            for p in &mut top {
                if let Some(y) = ground(*p).filter(|_| court.fits(*p, 0.)) {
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
            court::paving_block(&mut k, top, ring, key, dye);
            if ring == 2 {
                let mid = (top[0] + top[1] + top[2] + top[3]) * 0.25;
                let inset = top.map(|p| p.lerp(mid, 0.22) + Vec3::Y * 0.009);
                let inlay = if i % 5 == 0 { BRONZE } else { DARK };
                k.inlay(stock(inlay), |k| {
                    k.hewn(&inset.map(|p| p.to_array()), inlay)
                });
                let star = std::array::from_fn::<_, 4, _>(|i| {
                    ((inset[i] + inset[(i + 1) % 4]) * 0.5 + Vec3::Y * 0.009).to_array()
                });
                let glaze = if i % 5 == 0 { GOLD } else { mix(LIME, 0.87) };
                k.inlay(stock(glaze), |k| k.hewn(&star, glaze));
            }
        }
    }
    for s in [-1., 1.] {
        for (x, z, h) in [(1.68, -0.62, 1.91), (1.88, 0.33, 0.44), (1.40, 1.25, 0.24)] {
            let p = Vec3::new(s * x, 0., z) * (0.80 + 0.20 * court.plinth().x);
            if !(compact && h > 1.)
                && court.fits(p, 0.33)
                && let Some(y) = ground(p)
            {
                court::column(&mut k, p + Vec3::Y * y, h, s);
            }
        }
    }
    court.parapet(&mut k, ground);
    k
}

fn stock(dye: Dye) -> Stock {
    if [BRONZE, GOLD, PALE].contains(&dye) {
        Stock::Brass
    } else if dye == JADE || dye == DEEP {
        Stock::Glaze
    } else {
        Stock::Limestone
    }
}

use astrolabe::{Dial, gems, instrument};

#[test]
fn open_forecourt_and_a_landmark_above_the_riders() {
    let paving = pavement(&Court::default(), |_| Some(0.)).finish();
    let p = paving
        .attribute(Mesh::ATTRIBUTE_POSITION)
        .unwrap()
        .as_float3()
        .unwrap();
    assert!(
        p.iter()
            .all(|&[x, y, z]| x.is_finite() && (x.abs() > 0.90 || z < 0. || y < 0.10))
    );
    let globe = instrument(Dial::Sun);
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
