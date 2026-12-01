//! What the simulation is doing, made visible on the actors (TASK-242): buildings go up course by
//! course inside a timber scaffold as they are built (the fog shader cuts each site's model at the
//! height reached), villagers carry what they gather, and the fallen lie a while before sinking away.
//! Health bars and order acknowledgements are drawn with the other marks (`marks.rs`).
//!
//! Scaffolds and loads are plain `StandardMaterial` geometry, so the fog swap (`fog_material.rs`)
//! darkens them with the ground like any other scenery.
use bevy::camera::primitives::Aabb;
use bevy::light::NotShadowCaster;
use bevy::prelude::*;
use empire_contracts::generated::ResourceType;

use super::actors::ActorMark;
use super::fog_material::FoggedMaterial;

/// Shared meshes and materials for scaffolds, foundations and carried loads.
#[derive(Resource)]
pub(super) struct FeedbackKit {
    cube: Handle<Mesh>,
    log: Handle<Mesh>,
    basket: Handle<Mesh>,
    lump: Handle<Mesh>,
    weathered: Handle<StandardMaterial>,
    lumber: Handle<StandardMaterial>,
    earth: Handle<StandardMaterial>,
    bark: Handle<StandardMaterial>,
    straw: Handle<StandardMaterial>,
    berries: Handle<StandardMaterial>,
    sack: Handle<StandardMaterial>,
    gold: Handle<StandardMaterial>,
    stone: Handle<StandardMaterial>,
}

pub(super) fn make_kit(mut commands: Commands, mut meshes: ResMut<Assets<Mesh>>, mut materials: ResMut<Assets<StandardMaterial>>) {
    let mut matte = |r: f32, g: f32, b: f32| {
        materials.add(StandardMaterial { base_color: Color::srgb(r, g, b), perceptual_roughness: 0.92, ..default() })
    };
    let (weathered, lumber, earth) = (matte(0.30, 0.22, 0.15), matte(0.64, 0.50, 0.33), matte(0.27, 0.22, 0.17));
    let (bark, straw, berries) = (matte(0.34, 0.24, 0.16), matte(0.70, 0.58, 0.34), matte(0.56, 0.17, 0.14));
    let (sack, stone) = (matte(0.50, 0.42, 0.31), matte(0.60, 0.60, 0.58));
    let gold = materials.add(StandardMaterial {
        base_color: Color::srgb(0.86, 0.66, 0.26),
        metallic: 0.85,
        perceptual_roughness: 0.38,
        ..default()
    });
    commands.insert_resource(FeedbackKit {
        cube: meshes.add(Cuboid::new(1.0, 1.0, 1.0)),
        log: meshes.add(Cylinder::new(0.026, 0.36).mesh().resolution(7)),
        basket: meshes.add(Cylinder::new(0.072, 0.075).mesh().resolution(10)),
        lump: meshes.add(Sphere::new(0.05).mesh().ico(1).unwrap_or_else(|_| Sphere::new(0.05).mesh().build())),
        weathered,
        lumber,
        earth,
        bark,
        straw,
        berries,
        sack,
        gold,
        stone,
    });
}

// ---------------------------------------------------------------------------------------------------
// Construction

/// A building actor: its glTF model is a child of the actor, measured once its meshes have bounds.
#[derive(Component)]
pub(super) struct BuildingModel {
    pub model: Entity,
    /// Half the footprint side, in tiles.
    pub half: f32,
    /// Model height in tiles, measured once its meshes have bounds.
    pub height: Option<f32>,
}

/// A building still being built: `permille` from the simulation, `shown` eased toward it. While it
/// stands, its meshes wear site copies of their fogged materials, cut at the height reached.
#[derive(Component)]
pub(super) struct Construction {
    pub permille: i32,
    pub shown: f32,
    scaffold: Option<Entity>,
    /// (shared material, this site's cut copy)
    copies: Vec<(Handle<FoggedMaterial>, Handle<FoggedMaterial>)>,
    cut: f32,
}

impl Construction {
    pub fn new(permille: i32) -> Self {
        Self { permille, shown: permille as f32 / 1000.0, scaffold: None, copies: Vec::new(), cut: f32::NAN }
    }
}

/// A first guess at a model's height before its meshes are measured.
pub(super) fn estimated_height(half: f32) -> f32 {
    1.0 + 2.2 * half
}

/// The first course shows as soon as the site is founded.
const FIRST_COURSE: f32 = 0.08;

/// Measure each building model once, from the world bounds of its meshes.
pub(super) fn measure_buildings(
    mut buildings: Query<(&mut BuildingModel, &mut ActorMark)>,
    children: Query<&Children>,
    bounds: Query<(&Aabb, &GlobalTransform)>,
    transforms: Query<&GlobalTransform>,
) {
    for (mut building, mut mark) in &mut buildings {
        if building.height.is_some() {
            continue;
        }
        let Ok(base) = transforms.get(building.model) else { continue };
        let top = children
            .iter_descendants(building.model)
            .filter_map(|entity| bounds.get(entity).ok())
            .map(|(aabb, at)| {
                let (c, h) = (Vec3::from(aabb.center), Vec3::from(aabb.half_extents));
                let m = at.affine().matrix3;
                // The highest corner: centre plus the half extents projected onto world up.
                at.transform_point(c).y + (m.x_axis.y * h.x).abs() + (m.y_axis.y * h.y).abs() + (m.z_axis.y * h.z).abs()
            })
            .reduce(f32::max);
        if let Some(top) = top {
            let height = (top - base.translation().y).max(0.5);
            building.height = Some(height);
            mark.height = height;
        }
    }
}

/// Build each site up to its progress, and put up or take down its scaffold.
#[allow(clippy::too_many_arguments)] // each argument is a distinct store the site touches once
pub(super) fn raise_buildings(
    mut commands: Commands,
    kit: Option<Res<FeedbackKit>>,
    time: Res<Time>,
    mut sites: Query<(Entity, &BuildingModel, &mut Construction, &GlobalTransform)>,
    children: Query<&Children>,
    worn: Query<&MeshMaterial3d<FoggedMaterial>>,
    mut fogged: ResMut<Assets<FoggedMaterial>>,
) {
    let Some(kit) = kit else { return };
    let k = 1.0 - (-6.0 * time.delta_secs()).exp();
    for (root, building, mut site, at) in &mut sites {
        let height = building.height.unwrap_or_else(|| estimated_height(building.half));
        let target = site.permille as f32 / 1000.0;
        site.shown += (target - site.shown) * k;
        let complete = site.permille >= 1000 && site.shown > 0.995;
        // Every mesh wears this site's cut copy of its material (scenes load over several frames, and
        // the fog swap lands a frame late), and gets its shared material back once the building stands.
        for entity in children.iter_descendants(building.model) {
            let Ok(material) = worn.get(entity) else { continue };
            let id = material.id();
            if complete {
                if let Some((shared, _)) = site.copies.iter().find(|(_, copy)| copy.id() == id) {
                    commands.entity(entity).insert(MeshMaterial3d(shared.clone())).remove::<NotShadowCaster>();
                }
                continue;
            }
            if site.copies.iter().any(|(_, copy)| copy.id() == id) {
                continue;
            }
            let copy = match site.copies.iter().find(|(shared, _)| shared.id() == id) {
                Some((_, copy)) => copy.clone(),
                None => {
                    let Some(mut cut) = fogged.get(id).cloned() else { continue };
                    // Open walls show their inside, which the shader shades.
                    cut.base.double_sided = true;
                    cut.base.cull_mode = None;
                    let base = at.translation().y;
                    cut.extension.params.cut = Vec4::new(base + FIRST_COURSE, 1.0, base, 0.0);
                    let copy = fogged.add(cut);
                    site.copies.push((material.0.clone(), copy.clone()));
                    site.cut = f32::NAN;
                    copy
                }
            };
            // A half-built house must not throw a whole house's shadow; the scaffold still does.
            commands.entity(entity).insert((MeshMaterial3d(copy), NotShadowCaster));
        }
        if complete {
            if let Some(scaffold) = site.scaffold.take() {
                commands.entity(scaffold).despawn();
            }
            commands.entity(root).remove::<Construction>();
            continue;
        }
        let cut = at.translation().y + FIRST_COURSE + site.shown * (height - FIRST_COURSE);
        // The first pass always writes (the stored cut starts as NaN).
        if site.cut.is_nan() || (cut - site.cut).abs() >= 0.002 {
            site.cut = cut;
            for (_, copy) in &site.copies {
                if let Some(mut material) = fogged.get_mut(copy) {
                    material.extension.params.cut.x = cut;
                }
            }
        }
        if site.scaffold.is_none() && building.height.is_some() {
            site.scaffold = Some(spawn_scaffold(&mut commands, &kit, root, building.half, height));
        }
    }
}

/// A timber scaffold round a footprint: a plank floor, corner and middle poles, ledgers every storey
/// and one diagonal brace per side, all as children of the building actor.
fn spawn_scaffold(commands: &mut Commands, kit: &FeedbackKit, root: Entity, half: f32, height: f32) -> Entity {
    let reach = half + 0.08;
    let tall = height * 0.86 + 0.15;
    let piece = |at: Vec3, size: Vec3, rotation: Quat, material: &Handle<StandardMaterial>| {
        (Mesh3d(kit.cube.clone()), MeshMaterial3d(material.clone()), Transform { translation: at, rotation, scale: size })
    };
    commands
        .spawn((Transform::default(), Visibility::default(), ChildOf(root)))
        .with_children(|s| {
            s.spawn(piece(Vec3::Y * 0.02, Vec3::new(half * 2.0, 0.05, half * 2.0), Quat::IDENTITY, &kit.earth));
            let posts = if half > 1.2 { vec![-1.0, 0.0, 1.0] } else { vec![-1.0, 1.0] };
            for &px in &posts {
                for &pz in &posts {
                    // Corners and side middles, never the centre.
                    if px != 0.0 || pz != 0.0 {
                        let at = Vec3::new(px * reach, tall / 2.0, pz * reach);
                        s.spawn(piece(at, Vec3::new(0.055, tall, 0.055), Quat::IDENTITY, &kit.weathered));
                    }
                }
            }
            let storeys = ((tall / 0.75).floor() as i32).max(1);
            for level in 1..=storeys {
                let y = tall * level as f32 / storeys as f32 - 0.03;
                for (dir, side) in [(Vec3::X, Vec3::Z), (Vec3::Z, Vec3::X)] {
                    for sign in [-1.0, 1.0] {
                        let at = side * sign * reach + Vec3::Y * y;
                        let size = dir * (reach * 2.0 + 0.1) + (Vec3::ONE - dir) * 0.04;
                        s.spawn(piece(at, size, Quat::IDENTITY, &kit.lumber));
                    }
                }
            }
            // One brace per side, across the lowest storey.
            let rise = tall / storeys as f32;
            let span = reach * 2.0;
            let angle = rise.atan2(span);
            let length = (rise * rise + span * span).sqrt();
            for (yaw, side) in [(0.0, Vec3::Z), (std::f32::consts::FRAC_PI_2, Vec3::X), (std::f32::consts::PI, -Vec3::Z), (-std::f32::consts::FRAC_PI_2, -Vec3::X)] {
                let at = side * (reach + 0.03) + Vec3::Y * rise / 2.0;
                let rotation = Quat::from_rotation_y(yaw) * Quat::from_rotation_z(angle);
                s.spawn(piece(at, Vec3::new(length, 0.035, 0.035), rotation, &kit.weathered));
            }
        })
        .id()
}

// ---------------------------------------------------------------------------------------------------
// Carried loads

/// The load a unit carries back to a drop-off, as a child of the unit (models face +Z, ~0.82 tall).
pub(super) fn spawn_load(commands: &mut Commands, kit: &FeedbackKit, unit: Entity, load: ResourceType) -> Entity {
    let along_z = Quat::from_rotation_x(std::f32::consts::FRAC_PI_2);
    let mesh = |mesh: &Handle<Mesh>, material: &Handle<StandardMaterial>, at: Vec3, rotation: Quat, scale: Vec3| {
        (Mesh3d(mesh.clone()), MeshMaterial3d(material.clone()), Transform { translation: at, rotation, scale })
    };
    commands
        .spawn((Transform::default(), Visibility::default(), ChildOf(unit)))
        .with_children(|l| match load {
            // Three logs over the right shoulder, pointing ahead.
            ResourceType::Wood => {
                for (dx, dy) in [(0.0, 0.0), (0.05, 0.0), (0.025, 0.042)] {
                    l.spawn(mesh(&kit.log, &kit.bark, Vec3::new(0.12 + dx, 0.62 + dy, -0.02), along_z, Vec3::ONE));
                }
            }
            // A basket of berries on the hip.
            ResourceType::Food => {
                l.spawn(mesh(&kit.basket, &kit.straw, Vec3::new(0.17, 0.40, 0.05), Quat::IDENTITY, Vec3::ONE));
                l.spawn(mesh(&kit.lump, &kit.berries, Vec3::new(0.17, 0.44, 0.05), Quat::IDENTITY, Vec3::new(1.2, 0.6, 1.2)));
            }
            // A sack on the back with ore showing at its mouth.
            ResourceType::Gold => {
                l.spawn(mesh(&kit.lump, &kit.sack, Vec3::new(0.0, 0.52, -0.15), Quat::IDENTITY, Vec3::new(1.5, 1.8, 1.3)));
                l.spawn(mesh(&kit.lump, &kit.gold, Vec3::new(0.0, 0.62, -0.15), Quat::IDENTITY, Vec3::splat(0.55)));
            }
            // A dressed block on the shoulder.
            ResourceType::Stone => {
                l.spawn(mesh(&kit.cube, &kit.stone, Vec3::new(0.1, 0.66, -0.04), Quat::from_rotation_y(0.3), Vec3::new(0.15, 0.1, 0.13)));
            }
        })
        .id()
}

// ---------------------------------------------------------------------------------------------------
// The fallen

/// A unit that died in view and has left the simulation's view: it lies, then sinks away.
#[derive(Component)]
pub(super) struct Corpse {
    pub since: f32,
}

const LIE: f32 = 8.0;
const SINK: f32 = 3.0;

pub(super) fn sink_corpses(mut commands: Commands, time: Res<Time>, mut corpses: Query<(Entity, &Corpse, &mut Transform)>) {
    let now = time.elapsed_secs();
    for (entity, corpse, mut transform) in &mut corpses {
        let t = (now - corpse.since - LIE) / SINK;
        if t >= 1.0 {
            commands.entity(entity).despawn();
        } else if t > 0.0 {
            // Eased, and only a little per frame, so it settles rather than drops.
            transform.translation.y -= 0.55 * time.delta_secs() / SINK * (1.0 + t);
        }
    }
}
