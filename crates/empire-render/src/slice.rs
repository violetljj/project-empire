//! Blackwood vertical-slice review scene (TASK-239). `EMPIRE_SCENE=slice` replaces the risk lab's content
//! with a West European village and a steppe camp built only from the v2 assets, with woods, resources,
//! props and both armies in formation, so every asset is judged in context at the default zoom.
use super::lab::{Team, TEAM_COLOURS};
use super::vat::{self, VatBake, VatMaterial};
use bevy::gltf::{Gltf, GltfMaterial, GltfMesh};
use bevy::prelude::*;
use bevy::world_serialization::WorldAssetRoot;

/// `EMPIRE_SLICE_SKIP=trees,units,buildings,nature` leaves groups out, to find what the frame time pays for.
fn skip(group: &str) -> bool {
    std::env::var("EMPIRE_SLICE_SKIP").is_ok_and(|v| v.split(',').any(|g| g.trim() == group))
}

pub fn active() -> bool {
    super::scene() == super::Scene::Slice
}

pub struct SlicePlugin;

impl Plugin for SlicePlugin {
    fn build(&self, app: &mut App) {
        if active() {
            app.add_systems(Startup, spawn_slice).add_systems(Update, spawn_squads);
        }
    }
}

const STEPPE: &str = "steppe_nomad";

/// A building or prop: model id (without `v2_`), offset from the settlement centre, yaw in degrees.
type Place = (&'static str, f32, f32, f32);

/// The West European village grows along its road: houses in a line, strip fields behind, a palisade.
const VILLAGE: &[Place] = &[
    ("town_center_west_europe_dark", 0.0, 0.0, 0.0),
    ("house_west_europe", -5.0, -2.0, 0.0),
    ("house_west_europe", -5.0, 1.5, 0.0),
    ("house_west_europe", -1.5, 5.0, 90.0),
    ("house_west_europe", 2.0, 5.0, 90.0),
    ("barracks_west_europe", 5.5, -4.0, -90.0),
    ("stable_west_europe", 6.0, 0.5, -90.0),
    ("market_west_europe", 3.0, -7.5, 0.0),
    ("mill_west_europe", -9.0, 6.0, 0.0),
    ("farm_west_europe", -9.5, 9.5, 0.0),
    ("farm_west_europe", -6.0, 9.5, 0.0),
    ("farm_west_europe", -2.5, 9.5, 0.0),
    ("lumber_camp_west_europe", -9.0, -6.0, 0.0),
    ("mining_camp_west_europe", -3.0, -9.0, 0.0),
    ("watch_tower_west_europe", 9.0, 4.5, 0.0),
    ("haystack", -4.0, 7.2, 0.0),
    ("cart", -7.2, -0.5, 30.0),
    ("barrel", 4.2, -2.2, 0.0),
    ("barrel", 4.6, -1.6, 0.0),
    ("flagpole", 2.6, 2.6, 0.0),
    ("campfire", -2.0, -4.0, 0.0),
];

/// The steppe camp is a ring around the great ger.
const CAMP: &[Place] = &[
    ("town_center_steppe_nomad_dark", 0.0, 0.0, 0.0),
    ("house_steppe_nomad", -5.5, 0.0, 0.0),
    ("house_steppe_nomad", 5.5, 0.0, 0.0),
    ("house_steppe_nomad", 0.0, -5.5, 0.0),
    ("house_steppe_nomad", -4.0, -4.0, 0.0),
    ("house_steppe_nomad", 4.0, 4.0, 0.0),
    ("barracks_steppe_nomad", -5.0, 5.5, 45.0),
    ("stable_steppe_nomad", 5.0, -5.0, 45.0),
    ("market_steppe_nomad", -9.0, -3.5, 0.0),
    ("mill_steppe_nomad", 9.0, 3.0, 0.0),
    ("farm_steppe_nomad", 9.5, 7.0, 0.0),
    ("lumber_camp_steppe_nomad", 1.0, -9.5, 0.0),
    ("mining_camp_steppe_nomad", -9.5, 3.0, 0.0),
    ("watch_tower_steppe_nomad", 1.5, 8.5, 0.0),
    ("flagpole", 2.6, 2.6, 0.0),
    ("campfire", 0.0, 3.6, 0.0),
    ("cart", -2.5, -8.0, 70.0),
];

/// Wall runs: model, start, step, count. Palisade for the village, the steppe's own wall for the camp.
const WALLS: &[(&str, Vec2, Vec2, usize)] = &[
    ("palisade_wall_west_europe", Vec2::new(-26.0, 4.0), Vec2::new(0.0, 1.0), 9),
    ("palisade_gate_west_europe", Vec2::new(-26.0, 13.0), Vec2::ZERO, 1),
    ("palisade_wall_west_europe", Vec2::new(-26.0, 14.0), Vec2::new(0.0, 1.0), 5),
    ("stone_wall_steppe_nomad", Vec2::new(22.0, -24.0), Vec2::new(1.0, 0.0), 6),
    ("stone_gate_steppe_nomad", Vec2::new(28.0, -24.0), Vec2::ZERO, 1),
    ("stone_wall_west_europe", Vec2::new(-20.0, -6.0), Vec2::new(1.0, 0.0), 4),
    ("stone_gate_west_europe", Vec2::new(-16.0, -6.0), Vec2::ZERO, 1),
    ("palisade_wall_steppe_nomad", Vec2::new(18.0, 0.0), Vec2::new(0.0, 1.0), 5),
    ("palisade_gate_steppe_nomad", Vec2::new(18.0, 5.0), Vec2::ZERO, 1),
];

/// Woods: centre, radius, tree count, species.
const WOODS: &[(Vec2, f32, usize, &str)] = &[
    (Vec2::new(-24.0, -14.0), 7.0, 16, "oak"),
    (Vec2::new(-6.0, -24.0), 6.0, 12, "pine"),
    (Vec2::new(4.0, 22.0), 6.0, 12, "birch"),
    (Vec2::new(26.0, 10.0), 7.0, 14, "pine"),
    (Vec2::new(12.0, 12.0), 2.5, 4, "oak"),
];

/// Resources and loose nature: model, position, yaw.
const NATURE: &[Place] = &[
    ("gold_mine", 2.0, -14.0, 0.0),
    ("stone_mine", 5.0, -15.5, 40.0),
    ("gold_mine", 15.0, 18.0, 90.0),
    ("berry_bush", -16.0, 22.0, 0.0),
    ("berry_bush", -14.5, 23.5, 70.0),
    ("berry_bush", -17.5, 24.0, 140.0),
    ("rock", 10.0, 2.0, 0.0),
    ("rock", -6.0, 14.0, 120.0),
    ("cliff_block", -30.0, -2.0, 90.0),
    ("cliff_block", -30.0, -4.5, 90.0),
    ("shrub", 8.0, 8.0, 0.0),
    ("shrub", -18.0, 4.0, 60.0),
    ("shrub", 13.0, -3.0, 200.0),
    ("fence", -15.0, 18.0, 0.0),
    ("fence", -13.3, 18.0, 0.0),
    ("fence", -11.6, 18.0, 0.0),
];

const VILLAGE_CENTRE: Vec2 = Vec2::new(-14.0, 12.0);
const CAMP_CENTRE: Vec2 = Vec2::new(14.0, -12.0);

/// A block of one unit type: model, team, centre, columns, count, clip.
struct Squad {
    unit: &'static str,
    team: usize,
    centre: Vec2,
    columns: usize,
    count: usize,
    clip: &'static str,
}

const fn squad(unit: &'static str, team: usize, x: f32, z: f32, columns: usize, count: usize, clip: &'static str) -> Squad {
    Squad { unit, team, centre: Vec2::new(x, z), columns, count, clip }
}

/// Both armies face each other across the middle of the field.
const SQUADS: &[Squad] = &[
    squad("spearman_west_europe", 0, -2.5, 2.5, 6, 18, "idle"),
    squad("shield_swordsman_west_europe", 0, 0.8, 5.8, 5, 15, "idle"),
    squad("archer_west_europe", 0, -5.0, 5.0, 6, 12, "idle"),
    squad("knight_west_europe", 0, -6.0, -1.0, 4, 8, "idle"),
    squad("villager_west_europe", 0, -18.0, 19.0, 4, 8, "walk"),
    squad("spearman_steppe_nomad", 1, 2.5, -2.5, 6, 18, "idle"),
    squad("shield_swordsman_steppe_nomad", 1, -0.8, -5.8, 5, 10, "idle"),
    squad("archer_steppe_nomad", 1, 5.0, -5.0, 6, 12, "idle"),
    squad("steppe_mangudai_steppe_nomad", 1, 6.0, 1.0, 4, 12, "walk"),
    squad("villager_steppe_nomad", 1, 20.0, -2.0, 4, 8, "walk"),
];

fn model(id: &str) -> String {
    format!("models/v2/v2_{id}.glb")
}

/// Stable 0..1 jitter so the scene is the same every run.
fn jitter(i: usize, salt: u32) -> f32 {
    let mut x = (i as u32).wrapping_mul(747_796_405).wrapping_add(salt.wrapping_mul(2_891_336_453));
    x ^= x >> 16;
    x = x.wrapping_mul(0x7feb_352d);
    x ^= x >> 15;
    (x % 10_000) as f32 / 10_000.0
}

fn spawn_model(commands: &mut Commands, assets: &AssetServer, id: &str, at: Vec2, yaw: f32, scale: f32) -> Entity {
    commands.spawn((
        WorldAssetRoot(assets.load(GltfAssetLabel::Scene(0).from_asset(model(id)))),
        Transform::from_xyz(at.x, 0.0, at.y).with_rotation(Quat::from_rotation_y(yaw.to_radians())).with_scale(Vec3::splat(scale)),
    )).id()
}

fn spawn_slice(mut commands: Commands, assets: Res<AssetServer>) {
    let buildings = if skip("buildings") { [].as_slice() } else { [(VILLAGE, VILLAGE_CENTRE, 0usize), (CAMP, CAMP_CENTRE, 1)].as_slice() };
    for &(places, centre, team) in buildings {
        for &(id, x, z, yaw) in places {
            let entity = spawn_model(&mut commands, &assets, id, centre + Vec2::new(x, z), yaw, 1.0);
            commands.entity(entity).insert(Team(team));
        }
    }
    for &(id, start, step, count) in if skip("buildings") { [].as_slice() } else { WALLS } {
        let team = usize::from(id.contains(STEPPE));
        for k in 0..count {
            let at = start + step * k as f32 + Vec2::splat(0.5);
            let yaw = if step.x != 0.0 { 0.0 } else { 90.0 };
            let entity = spawn_model(&mut commands, &assets, id, at, yaw, 1.0);
            commands.entity(entity).insert(Team(team));
        }
    }
    let mut placed = 0;
    for &(centre, radius, count, species) in if skip("trees") { [].as_slice() } else { WOODS } {
        for i in 0..count {
            let n = placed + i;
            let angle = n as f32 * 2.399_963 + jitter(n, 1) * 0.6;
            let r = radius * ((i as f32 + 0.5) / count as f32).sqrt();
            let at = centre + Vec2::new(angle.cos(), angle.sin()) * r;
            let variant = match n % 3 { 0 => String::new(), k => format!("_v{}", k + 1) };
            let scale = 0.85 + jitter(n, 2) * 0.35;
            spawn_model(&mut commands, &assets, &format!("{species}_tree{variant}"), at, jitter(n, 3) * 360.0, scale);
        }
        placed += count;
    }
    for &(id, x, z, yaw) in if skip("nature") { [].as_slice() } else { NATURE } {
        spawn_model(&mut commands, &assets, id, Vec2::new(x, z), yaw, 1.0);
    }

    let mut pending = Vec::new();
    for squad in if skip("units") { [].as_slice() } else { SQUADS } {
        let name = format!("v2_{}", squad.unit);
        if pending.iter().any(|p: &PendingKind| p.name == name) {
            continue;
        }
        let bake = std::fs::read_to_string(super::lab::asset_root().join(format!("vat/{name}/vat.json")))
            .map_err(|e| e.to_string())
            .and_then(|json| VatBake::read(&json));
        match bake {
            Ok(bake) => pending.push(PendingKind {
                gltf: assets.load(model(squad.unit)),
                textures: vat::load_bake_textures(&assets, &name),
                bake: Some(bake),
                name,
            }),
            Err(error) => error!(target: "empire_client::render::slice", "slice: {name} VAT bake unavailable: {error}"),
        }
    }
    commands.insert_resource(PendingKinds(pending));
    info!(target: "empire_client::render::slice", "slice: {} buildings and props, {} squads", VILLAGE.len() + CAMP.len() + NATURE.len(), SQUADS.len());
}

struct PendingKind {
    name: String,
    gltf: Handle<Gltf>,
    bake: Option<VatBake>,
    textures: (Handle<Image>, Handle<Image>),
}

#[derive(Resource)]
struct PendingKinds(Vec<PendingKind>);

/// As each unit's glTF and bake finish loading, build its VAT kind and spawn every squad of it.
#[allow(clippy::too_many_arguments)] // a one-off review system; each argument is a distinct asset store
fn spawn_squads(
    mut commands: Commands,
    pending: Option<ResMut<PendingKinds>>,
    gltfs: Res<Assets<Gltf>>,
    skins: Res<Assets<bevy::gltf::GltfSkin>>,
    gltf_meshes: Res<Assets<GltfMesh>>,
    gltf_materials: Res<Assets<GltfMaterial>>,
    images: Res<Assets<Image>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<VatMaterial>>,
) {
    let Some(mut pending) = pending else { return };
    let mut index = 0;
    while index < pending.0.len() {
        let entry = &mut pending.0[index];
        let ready = gltfs.get(&entry.gltf).is_some() && images.get(&entry.textures.0).is_some() && images.get(&entry.textures.1).is_some();
        let Some(gltf) = gltfs.get(&entry.gltf).filter(|_| ready) else {
            index += 1;
            continue;
        };
        let Some(bake) = entry.bake.take() else { index += 1; continue };
        match vat::build_unit_kind(bake, gltf, &skins, &gltf_meshes, &gltf_materials, &mut meshes, &mut materials, entry.textures.clone(), &TEAM_COLOURS) {
            Ok(kind) => {
                for squad in SQUADS.iter().filter(|s| format!("v2_{}", s.unit) == entry.name) {
                    spawn_squad(&mut commands, &kind, squad);
                }
                pending.0.swap_remove(index);
            }
            Err(bake) => {
                entry.bake = Some(*bake);
                index += 1;
            }
        }
    }
    if pending.0.is_empty() {
        commands.remove_resource::<PendingKinds>();
    }
}

fn spawn_squad(commands: &mut Commands, kind: &vat::VatUnitKind, squad: &Squad) {
    // Face the other army: the village lies towards -x +z, the camp towards +x -z.
    let facing = if squad.team == 0 { 135.0f32 } else { -45.0 }.to_radians();
    let rotation = Quat::from_rotation_y(facing);
    let mounted = squad.unit.contains("knight") || squad.unit.contains("mangudai");
    let spacing = if mounted { Vec2::new(1.1, 1.5) } else { Vec2::new(0.8, 0.8) };
    let half = (squad.columns as f32 - 1.0) * spacing.x / 2.0;
    for i in 0..squad.count {
        let (row, col) = (i / squad.columns, i % squad.columns);
        let local = Vec3::new(col as f32 * spacing.x - half + (jitter(i, 7) - 0.5) * 0.15, 0.0, -(row as f32) * spacing.y);
        let at = Vec3::new(squad.centre.x, 0.0, squad.centre.y) + rotation * local;
        let yaw = Quat::from_rotation_y(facing + (jitter(i, 9) - 0.5) * 0.3);
        vat::spawn_unit(commands, kind, Transform::from_translation(at).with_rotation(yaw), squad.team, squad.clip, jitter(i, 11) * 2.0);
    }
}
