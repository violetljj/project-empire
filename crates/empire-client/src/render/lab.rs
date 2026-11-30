//! TASK-218 risk lab: does the existing art survive the move to Bevy, and how far does it scale?
//!
//! Spawns town centres and houses for two teams plus a field of villagers, each playing one of the six
//! authored clips with a staggered start. Team colour replaces every `MAT_TEAM_COLOR` slot.
//! `EMPIRE_LAB_UNITS` sets the villager count (default 48) for the 2000+ unit test.
use bevy::camera::ScalingMode;
use bevy::gltf::GltfMaterialName;
use bevy::light::{CascadeShadowConfigBuilder, GlobalAmbientLight};
use bevy::prelude::*;
use bevy::world_serialization::{WorldAssetRoot, WorldInstanceReady};

const VILLAGER: &str = "models/units/villager.glb";
const TOWN_CENTER: &str = "models/buildings/town_center_west_europe_dark.glb";
const HOUSE: &str = "models/buildings/house_west_europe_feudal.glb";
/// Clip order inside villager.glb: attack, build, death, gather, idle, walk.
const CLIP_COUNT: usize = 6;
const TEAM_COLOURS: [Color; 2] = [Color::srgb(0.16, 0.36, 0.78), Color::srgb(0.78, 0.18, 0.14)];

pub struct LabPlugin;

impl Plugin for LabPlugin {
    fn build(&self, app: &mut App) {
        app.insert_resource(GlobalAmbientLight { color: Color::srgb(0.85, 0.88, 1.0), brightness: 450.0, ..default() })
            .insert_resource(ClearColor(Color::srgb(0.11, 0.12, 0.11)))
            .add_systems(Startup, (setup_stage, spawn_lab))
            .add_observer(dress_instance);
    }
}

#[derive(Component)]
struct Team(usize);

#[derive(Component)]
struct Clip {
    index: usize,
    offset: f32,
}

#[derive(Resource)]
struct LabAssets {
    graph: Handle<AnimationGraph>,
    nodes: Vec<AnimationNodeIndex>,
    team_materials: [Handle<StandardMaterial>; 2],
}

pub fn lab_unit_count() -> usize {
    std::env::var("EMPIRE_LAB_UNITS").ok().and_then(|v| v.parse().ok()).unwrap_or(48)
}

fn setup_stage(mut commands: Commands, mut meshes: ResMut<Assets<Mesh>>, mut materials: ResMut<Assets<StandardMaterial>>) {
    // 45° RTS view, the same framing as the browser client.
    commands.spawn((
        Camera3d::default(),
        Projection::from(OrthographicProjection {
            scaling_mode: ScalingMode::FixedVertical { viewport_height: 34.0 },
            ..OrthographicProjection::default_3d()
        }),
        Transform::from_xyz(40.0, 40.0, 40.0).looking_at(Vec3::ZERO, Vec3::Y),
    ));
    commands.spawn((
        DirectionalLight { shadow_maps_enabled: true, illuminance: 9000.0, ..default() },
        Transform::from_xyz(-30.0, 50.0, 20.0).looking_at(Vec3::ZERO, Vec3::Y),
        CascadeShadowConfigBuilder { maximum_distance: 140.0, ..default() }.build(),
    ));
    commands.spawn((
        Mesh3d(meshes.add(Plane3d::default().mesh().size(240.0, 240.0))),
        MeshMaterial3d(materials.add(StandardMaterial {
            base_color: Color::srgb(0.42, 0.47, 0.30),
            perceptual_roughness: 0.95,
            ..default()
        })),
    ));
}

fn spawn_lab(
    mut commands: Commands,
    assets: Res<AssetServer>,
    mut graphs: ResMut<Assets<AnimationGraph>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
) {
    let clips = (0..CLIP_COUNT).map(|i| assets.load(GltfAssetLabel::Animation(i).from_asset(VILLAGER)));
    let (graph, nodes) = AnimationGraph::from_clips(clips);
    let team_materials = TEAM_COLOURS.map(|colour| materials.add(StandardMaterial {
        base_color: colour,
        perceptual_roughness: 0.75,
        ..default()
    }));
    commands.insert_resource(LabAssets { graph: graphs.add(graph), nodes, team_materials });

    for (team, side) in [(0usize, -1.0f32), (1, 1.0)] {
        commands.spawn((
            WorldAssetRoot(assets.load(GltfAssetLabel::Scene(0).from_asset(TOWN_CENTER))),
            Transform::from_xyz(side * 9.0, 0.0, -side * 9.0),
            Team(team),
        ));
        for k in 0..2 {
            commands.spawn((
                WorldAssetRoot(assets.load(GltfAssetLabel::Scene(0).from_asset(HOUSE))),
                Transform::from_xyz(side * (4.0 + 5.0 * k as f32), 0.0, -side * 15.0),
                Team(team),
            ));
        }
    }

    // A square field of villagers between the two towns; spacing keeps them readable at any count.
    let count = lab_unit_count();
    let per_row = (count as f32).sqrt().ceil() as usize;
    let spacing = 1.1;
    let half = per_row as f32 * spacing / 2.0;
    let villager = assets.load(GltfAssetLabel::Scene(0).from_asset(VILLAGER));
    for i in 0..count {
        let (row, col) = (i / per_row, i % per_row);
        commands.spawn((
            WorldAssetRoot(villager.clone()),
            Transform::from_xyz(col as f32 * spacing - half, 0.0, row as f32 * spacing - half)
                .with_rotation(Quat::from_rotation_y(i as f32 * 0.7)),
            Team(i % 2),
            Clip { index: i % CLIP_COUNT, offset: (i % 17) as f32 * 0.13 },
        ));
    }
    info!("risk lab: {count} villagers, 2 town centres, 4 houses");
}

/// Once an instance exists: team colour on its `MAT_TEAM_COLOR` meshes, and its clip on the animation player.
fn dress_instance(
    ready: On<WorldInstanceReady>,
    mut commands: Commands,
    lab: Res<LabAssets>,
    roots: Query<(&Team, Option<&Clip>)>,
    children: Query<&Children>,
    slots: Query<&GltfMaterialName>,
    mut players: Query<&mut AnimationPlayer>,
) {
    let root = ready.entity;
    let Ok((team, clip)) = roots.get(root) else { return };
    for entity in children.iter_descendants(root) {
        if slots.get(entity).is_ok_and(|name| name.0 == "MAT_TEAM_COLOR") {
            commands.entity(entity).insert(MeshMaterial3d(lab.team_materials[team.0].clone()));
        }
        if let (Some(clip), Ok(mut player)) = (clip, players.get_mut(entity)) {
            player.play(lab.nodes[clip.index]).repeat().seek_to(clip.offset);
            commands.entity(entity).insert(AnimationGraphHandle(lab.graph.clone()));
        }
    }
}
