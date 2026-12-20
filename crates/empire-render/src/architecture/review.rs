//! Opt-in studio contact sheet. EMPIRE_SCENE=lab EMPIRE_ARCH_REVIEW=market (or
//! town_center@castle, or a style name for its whole core catalogue). Add
//! EMPIRE_ARCH_INK=1 to remove every material cue including the player colour.
use super::{Kit, Site, TRADITIONS};
use crate::lab::{Team, asset_root};
use crate::terrain::TerrainMaterial;
use bevy::prelude::*;
use bevy::world_serialization::WorldAssetRoot;

pub(crate) fn review_requested() -> bool {
    crate::scene() == crate::Scene::Lab && std::env::var_os("EMPIRE_ARCH_REVIEW").is_some()
}

pub(super) const TYPES: [&str; 31] = [
    "town_center",
    "house",
    "market",
    "mill",
    "farm",
    "granary",
    "lumber_camp",
    "mining_camp",
    "barracks",
    "archery_range",
    "stable",
    "blacksmith",
    "siege_workshop",
    "arsenal",
    "war_camp",
    "outpost",
    "palisade_wall",
    "palisade_gate",
    "stone_wall",
    "stone_gate",
    "watch_tower",
    "keep_tower",
    "stone_bastion",
    "castle",
    "dock",
    "harbor_fort",
    "guild_hall",
    "treasury_vault",
    "monastery",
    "university",
    "wonder",
];

#[derive(Resource)]
pub(super) struct Plate {
    models: Vec<String>,
    cols: usize,
    rows: usize,
    height: f32,
}

pub(super) fn enable(app: &mut App) {
    let group = std::env::var("EMPIRE_ARCH_REVIEW").expect("review name");
    let stem = |id: &str, style: &str| {
        if style == "steppe_nomad" {
            let source = match id {
                "farm" => Some("v2_steppe_pasture_steppe_nomad"),
                "mill" => Some("v2_steppe_slaughter_site_steppe_nomad"),
                _ => None,
            };
            if let Some(plate) = source.filter(|name| asset_root().join(format!("models/v2/{name}.glb")).is_file()) {
                return plate.to_owned();
            }
        }
        if style == "west_europe" && matches!(id, "mill" | "farm" | "granary")
            && asset_root().join(format!("patina/assets/models/lot-{id}.glb")).is_file()
        {
            return format!("lot-{id}");
        }
        if id == "market" && style == "west_europe"
            && asset_root().join(crate::actors::ARCADE).is_file()
        {
            return "v2_market_west_europe_arcade".to_owned();
        }
        let (key, var) = id.split_once('@').unwrap_or((id, if id == "town_center" { "castle" } else { "" }));
        if var.is_empty() { format!("v2_{key}_{style}") } else { format!("v2_{key}_{style}_{var}") }
    };
    let (cols, rows, models) = if TRADITIONS.iter().any(|&(style, _)| style == group) {
        (8, 4, TYPES.iter().map(|id| stem(id, &group)).collect())
    } else {
        (4, 2, TRADITIONS.iter().map(|(style, _)| stem(&group, style)).collect())
    };
    let height = std::env::var("EMPIRE_LAB_ZOOM").ok().and_then(|v| v.parse().ok()).unwrap_or(34.);
    app.insert_resource(Plate { models, cols, rows, height }).add_systems(Startup, place);
    if std::env::var("EMPIRE_ARCH_INK").is_ok_and(|v| v == "1") {
        app.add_systems(PostUpdate, ink);
    } else {
        // Use the exact in-match AO floor and indirect lighting. Unmodified lab PBR
        // crushes the original felt bakes to black in shadow. Bind a dummy image,
        // but skip map-edge clipping: the studio has no battlefield coordinates.
        app.add_systems(Startup, |mut commands: Commands, assets: Res<AssetServer>| {
            commands.insert_resource(crate::fog::FogImage(assets.add(Image::default())));
        })
        .add_systems(PostUpdate, crate::fog_material::fog_scenery::<true>);
    }
}

fn place(mut commands: Commands, assets: Res<AssetServer>, plate: Res<Plate>) {
    let root = asset_root();
    for name in &plate.models {
        let path = if name.starts_with("lot-") {
            format!("patina/assets/models/{name}.glb")
        } else {
            format!("models/v2/{name}.glb")
        };
        if !root.join(&path).is_file() {
            info!("studio: empty bay {name}");
            continue;
        }
        commands.spawn((WorldAssetRoot(assets.load(GltfAssetLabel::Scene(0).from_asset(path))), Team(0)));
    }
}

impl Plate {
    // Centre on the projected outline rather than the plot. Tall halls and low,
    // wide docks then use the same amount of paper, without touching their neighbours.
    pub(super) fn arrange(&self, commands: &mut Commands, root: Entity, stem: &str, site: &Site, kit: &Kit) {
        let Some(i) = self.models.iter().position(|name| name == stem) else { return };
        let (col, row) = (i % self.cols, i / self.cols);
        let (cell_w, cell_h) = (self.height * 1.6 / self.cols as f32, self.height / self.rows as f32);
        let eye = crate::look::CAMERA_OFFSET.normalize();
        let right = Vec3::Y.cross(eye).normalize();
        let up = eye.cross(right);
        let down = Vec3::new(eye.x, 0., eye.z).normalize();
        let yaw = Quat::from_rotation_y(std::f32::consts::FRAC_PI_2);
        let (mut lo, mut hi) = (Vec2::splat(f32::INFINITY), Vec2::splat(f32::NEG_INFINITY));
        let source = site.source.attribute(Mesh::ATTRIBUTE_POSITION).unwrap().as_float3().unwrap();
        for &p in source.iter().chain(&kit.points) {
            let p = yaw * Vec3::from(p);
            let screen = Vec2::new(p.dot(right), p.dot(up));
            lo = lo.min(screen);
            hi = hi.max(screen);
        }
        let size = hi - lo;
        let scale = (cell_w * 0.84 / size.x).min(cell_h * 0.80 / size.y);
        let center = (lo + hi) * 0.5 * scale;
        let dx = cell_w * (col as f32 + 0.5 - self.cols as f32 * 0.5) - center.x;
        let dy = cell_h * (self.rows as f32 * 0.5 - 0.5 - row as f32) - center.y;
        let at = right * dx + down * (dy / up.dot(down));
        commands.entity(root).insert(Transform::from_translation(at).with_rotation(yaw).with_scale(Vec3::splat(scale)));
        info!("studio: {stem} added={} triangles; bounds={:.2}x{:.2}", kit.indices.len() / 3, size.x, size.y);
    }
}

fn ink(
    mut commands: Commands,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut paper: Local<Option<Handle<StandardMaterial>>>,
    mut soot: Local<Option<Handle<StandardMaterial>>>,
    ground: Query<Entity, With<MeshMaterial3d<TerrainMaterial>>>,
    mut surfaces: Query<&mut MeshMaterial3d<StandardMaterial>, Added<MeshMaterial3d<StandardMaterial>>>,
) {
    let mut matte = |base_color| {
        materials.add(StandardMaterial { base_color, unlit: true, double_sided: true, cull_mode: None, ..default() })
    };
    let paper = paper.get_or_insert_with(|| matte(Color::linear_rgb(4., 3.67, 3.12)));
    let soot = soot.get_or_insert_with(|| matte(Color::BLACK));
    for entity in &ground {
        commands.entity(entity).remove::<MeshMaterial3d<TerrainMaterial>>().insert(MeshMaterial3d(paper.clone()));
    }
    for mut part in &mut surfaces {
        if part.0 != *paper {
            part.0 = soot.clone();
        }
    }
}
