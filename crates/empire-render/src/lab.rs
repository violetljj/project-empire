//! TASK-218 risk lab: does the existing art survive the move to Bevy, and how far does it scale?
//!
//! Spawns town centres and houses for two teams plus a field of villagers, each playing one of the six
//! authored clips with a staggered start. Team colour replaces every `MAT_TEAM_COLOR` slot.
//! `EMPIRE_LAB_UNITS` sets the villager count (default 48) for the 2000+ unit test. Villagers use vertex
//! animation textures (`vat.rs`); `EMPIRE_LAB_SKINNED=1` brings back skinned animation for comparison.
use super::vat::{self, VatBake, VatMaterial, VatUnitKind};
use bevy::gltf::{Gltf, GltfMaterial, GltfMaterialName, GltfMesh};
use bevy::prelude::*;
use bevy::world_serialization::{WorldAssetRoot, WorldInstanceReady};

const VILLAGER: &str = "models/units/villager.glb";
/// Per team: the TASK-239 v2 town centres (Holy Shield, Sky Khanate). `EMPIRE_LAB_OLD_TC=1` brings back the old one.
const TOWN_CENTERS: [&str; 2] = ["models/v2/v2_town_center_west_europe_dark.glb", "models/v2/v2_town_center_steppe_nomad_dark.glb"];
const OLD_TOWN_CENTER: &str = "models/buildings/town_center_west_europe_dark.glb";
const HOUSE: &str = "models/buildings/house_west_europe_feudal.glb";
/// Clip order inside villager.glb: attack, build, death, gather, idle, walk.
const CLIP_COUNT: usize = 6;
/// Seat dyes by colour index: the reviewed blue and red, then the minimap's six (minimap.js), as many as
/// the VAT shader's team slots.
pub(super) const TEAM_COLOURS: [Color; 8] = [
    Color::srgb(0.16, 0.36, 0.78),
    Color::srgb(0.78, 0.18, 0.14),
    Color::srgb(0.184, 0.522, 0.353),
    Color::srgb(0.839, 0.620, 0.180),
    Color::srgb(0.0, 0.639, 0.769),
    Color::srgb(0.502, 0.353, 0.835),
    Color::srgb(0.443, 0.502, 0.588),
    Color::srgb(0.867, 0.420, 0.125),
];

pub struct LabPlugin;

impl Plugin for LabPlugin {
    fn build(&self, app: &mut App) {
        // Camera, light, sky and ground come from `look.rs`; the lab only places the content.
        app.add_systems(Startup, spawn_lab)
            .add_systems(Update, (spawn_vat_field, march))
            .add_observer(dress_instance);
    }
}

#[derive(Component)]
pub(super) struct Team(pub(super) usize);

#[derive(Component)]
struct Clip {
    index: usize,
    offset: f32,
}

#[derive(Resource)]
struct LabAssets {
    graph: Handle<AnimationGraph>,
    nodes: Vec<AnimationNodeIndex>,
    team_materials: [Handle<StandardMaterial>; TEAM_COLOURS.len()],
}

/// Marks lab units that `EMPIRE_LAB_MOVE=1` keeps marching, to measure the cost of moving armies.
#[derive(Component)]
struct Marching(Vec3);

/// Every marked unit walks a small circle each frame, so every transform is dirty every frame.
fn march(time: Res<Time>, mut units: Query<(&mut Transform, &Marching)>) {
    let t = time.elapsed_secs();
    for (mut transform, Marching(home)) in &mut units {
        let phase = t * 0.8 + home.x * 0.37 + home.z * 0.21;
        transform.translation = *home + Vec3::new(phase.cos(), 0.0, phase.sin()) * 0.6;
        transform.rotation = Quat::from_rotation_y(-phase);
    }
}

/// Villagers waiting for their glTF and bake to load.
#[derive(Resource)]
struct PendingVat {
    gltf: Handle<Gltf>,
    bake: Option<VatBake>,
    textures: (Handle<Image>, Handle<Image>),
}

const CLIP_NAMES: [&str; 6] = ["idle", "walk", "gather", "build", "attack", "death"];

fn skinned() -> bool {
    std::env::var("EMPIRE_LAB_SKINNED").is_ok_and(|v| v == "1")
}

pub(super) fn asset_root() -> std::path::PathBuf {
    if let Some(root) = std::env::var_os("BEVY_ASSET_ROOT") {
        return std::path::PathBuf::from(root).join("assets");
    }
    if let Some(assets) = std::env::current_exe().ok()
        .and_then(|exe| exe.parent().map(|dir| dir.join("assets")))
        && assets.is_dir()
    {
        return assets;
    }
    std::path::PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../empire-client/assets")
}

fn town_center(team: usize) -> &'static str {
    if std::env::var("EMPIRE_LAB_OLD_TC").is_ok_and(|v| v == "1") { OLD_TOWN_CENTER } else { TOWN_CENTERS[team] }
}

fn villager_slot(i: usize, count: usize) -> Transform {
    let per_row = (count as f32).sqrt().ceil() as usize;
    let spacing = 1.1;
    let half = per_row as f32 * spacing / 2.0;
    let (row, col) = (i / per_row, i % per_row);
    Transform::from_xyz(col as f32 * spacing - half, 0.0, row as f32 * spacing - half)
        .with_rotation(Quat::from_rotation_y(i as f32 * 0.7))
}

pub fn lab_unit_count() -> usize {
    std::env::var("EMPIRE_LAB_UNITS").ok().and_then(|v| v.parse().ok()).unwrap_or(48)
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
    if super::scene() != super::Scene::Lab || super::architecture::review_requested() {
        return; // other scenes place their own content; the lab only lends team colour
    }

    for (team, side) in [(0usize, -1.0f32), (1, 1.0)] {
        commands.spawn((
            WorldAssetRoot(assets.load(GltfAssetLabel::Scene(0).from_asset(town_center(team)))),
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
    if skinned() {
        let villager = assets.load(GltfAssetLabel::Scene(0).from_asset(VILLAGER));
        for i in 0..count {
            commands.spawn((
                WorldAssetRoot(villager.clone()),
                villager_slot(i, count),
                Team(i % 2),
                Clip { index: i % CLIP_COUNT, offset: (i % 17) as f32 * 0.13 },
            ));
        }
    } else {
        let bake = std::fs::read_to_string(asset_root().join("vat/villager/vat.json"))
            .map_err(|e| e.to_string())
            .and_then(|json| VatBake::read(&json));
        match bake {
            Ok(bake) => commands.insert_resource(PendingVat {
                gltf: assets.load(VILLAGER),
                bake: Some(bake),
                textures: vat::load_bake_textures(&assets, "villager"),
            }),
            Err(error) => error!(target: "empire_client::render::lab", "villager VAT bake unavailable: {error}"),
        }
    }
    info!(target: "empire_client::render::lab", "risk lab: {count} villagers ({}), 2 town centres, 4 houses", if skinned() { "skinned" } else { "VAT" });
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

/// Once the villager glTF and bake are loaded, build the VAT unit kind and spawn the field.
#[allow(clippy::too_many_arguments)] // a one-off lab system; each argument is a distinct asset store
fn spawn_vat_field(
    mut commands: Commands,
    pending: Option<ResMut<PendingVat>>,
    gltfs: Res<Assets<Gltf>>,
    skins: Res<Assets<bevy::gltf::GltfSkin>>,
    gltf_meshes: Res<Assets<GltfMesh>>,
    gltf_materials: Res<Assets<GltfMaterial>>,
    images: Res<Assets<Image>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<VatMaterial>>,
) {
    let Some(mut pending) = pending else { return };
    let Some(gltf) = gltfs.get(&pending.gltf) else { return };
    if images.get(&pending.textures.0).is_none() || images.get(&pending.textures.1).is_none() {
        return;
    }
    let Some(bake) = pending.bake.take() else { return };
    let kind: VatUnitKind = match vat::build_unit_kind(bake, gltf, &skins, &gltf_meshes, &gltf_materials, &mut meshes,
        &mut materials, pending.textures.clone(), &TEAM_COLOURS) {
        Ok(kind) => kind,
        Err(bake) => {
            pending.bake = Some(*bake);
            return;
        }
    };
    let count = lab_unit_count();
    for i in 0..count {
        let clip = CLIP_NAMES[i % CLIP_NAMES.len()];
        let slot = villager_slot(i, count);
        let unit = vat::spawn_unit(&mut commands, &kind, slot, i % 2, clip, (i % 17) as f32 * 0.13);
        if std::env::var("EMPIRE_LAB_MOVE").is_ok_and(|v| v == "1") {
            commands.entity(unit).insert(Marching(slot.translation));
        }
    }
    info!(target: "empire_client::render::lab", "risk lab: spawned {count} VAT villagers ({} parts each)", kind.parts.len());
    commands.remove_resource::<PendingVat>();
}
