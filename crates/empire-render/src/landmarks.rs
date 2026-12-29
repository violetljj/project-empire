//! Age-up compounds for styles without a dedicated landmark GLB. The district is a single
//! actor: its halls, court and furnishings rise together and obey the same fog and ownership.
use bevy::prelude::*;
use bevy::world_serialization::{WorldAssetRoot, WorldInstanceReady};

mod accents;
use super::actors::v2_exists;
use super::architecture::{Joinery, surfaces};
use super::feedback::BuildingModel;
use super::lab::{TEAM_COLOURS, Team};
use accents::Trim;

pub(super) fn spawn(
    commands: &mut Commands,
    assets: &AssetServer,
    id: &str,
    style: Option<&str>,
    team: Option<usize>,
) -> Option<Entity> {
    let (style, team) = (style?, team?);
    // The caller has already tried the native scene. Never let an incomplete set turn into
    // a few loose barrels: keep the ordinary, visible placeholder until the whole kit exists.
    let [r, g, b, _] = TEAM_COLOURS[team].to_linear().to_f32_array();
    let court = compose(id, style, Vec3::new(r, g, b))?;
    if let Some((missing, _)) = court.scenes.iter().find(|(path, _)| !v2_exists(path)) {
        warn!("landmark {id} ({style}) missing {missing}; using the building placeholder");
        return None;
    }
    let mut root = commands.spawn((Transform::IDENTITY, Visibility::default()));
    root.with_children(|children| {
        for (path, transform) in court.scenes {
            let scene = assets.load(GltfAssetLabel::Scene(0).from_asset(path));
            children.spawn((WorldAssetRoot(scene), transform, Team(team))).observe(remeasure);
        }
    });
    let compound = root.id();
    let trim = assets.add(court.trim.finish());
    // A few halls have no dedicated GLB. Reuse the same opaque material
    // as a normal building's additions, including the first spawn on a map.
    commands.queue(move |world: &mut World| {
        if world.get_entity(compound).is_err() {
            return;
        }
        let material = match world.resource::<Joinery>().material.clone() {
            Some(h) => h,
            None => {
                let surface = surfaces::material(&mut world.resource_mut::<Assets<Image>>());
                let handle = world.resource_mut::<Assets<StandardMaterial>>().add(surface);
                world.resource_mut::<Joinery>().material = Some(handle.clone());
                handle
            }
        };
        world.spawn((ChildOf(compound), Mesh3d(trim), MeshMaterial3d(material)));
    });
    info!("landmark {id} ({style}): local compound");
    Some(compound)
}

// A small forecourt prop can finish loading before the roof. Reuse the building system to
// measure once more when each glTF instance arrives rather than polling every built landmark.
fn remeasure(ready: On<WorldInstanceReady>, parents: Query<&ChildOf>, mut buildings: Query<&mut BuildingModel>) {
    for parent in parents.iter_ancestors(ready.entity) {
        if let Ok(mut building) = buildings.get_mut(parent) {
            building.height = None;
            break;
        }
    }
}

struct Court {
    scenes: Vec<(String, Transform)>,
    trim: Trim,
}

// Each scene's base is centred at y=0. The first two ages use a 3×3 plot, imperial a 4×4.
// Keep each pad in its own bay to avoid coincident paving and flickering at shallow angles.
fn compose(id: &str, style: &str, dye: Vec3) -> Option<Court> {
    let mut court = Court { scenes: Vec::new(), trim: Trim::new(style) };
    let mut hall = |key: &str, x: f32, z: f32, w: f32, d: f32, rise: f32| {
        let span = match key {
            "stone_gate" | "watch_tower" => 1.0,
            "keep_tower" => 2.0,
            _ => 3.0,
        };
        let transform = Transform::from_xyz(x, 0., z).with_scale(Vec3::new(w / span, rise, d / span));
        court.scenes.push((format!("models/v2/v2_{key}_{style}.glb"), transform));
    };
    let trim = &mut court.trim;
    match id {
        "landmark_feudal_eco" => {
            // Sealed vault behind a customs gate, with two cloth-covered counting stalls.
            hall("treasury_vault", 0., -0.40, 2.78, 2.13, 1.03);
            hall("stone_gate", 0., 1.04, 0.98, 0.71, 0.85);
            for sign in [-1., 1.] {
                trim.stall(sign * 0.99, 1.04, 0.82, dye);
            }
            court.goods("barrel", -1.15, 1.14, 0.35);
            court.goods("cargo_wheat", 1.02, 1.12, 0.46);
        }
        "landmark_feudal_mil" => {
            // Off-centre belfry and open drill yard: not the paired towers of the command.
            hall("barracks", -0.40, -0.39, 2.12, 2.09, 1.09);
            hall("watch_tower", 1.08, -1.00, 0.75, 0.85, 1.06);
            hall("stone_gate", -0.39, 1.08, 1.30, 0.77, 0.86);
            trim.standard(1.06, 0.79, 1.80, dye);
            trim.standard(0.60, 1.23, 1.34, dye);
            trim.wall(-1.25, 1.12, 0.37);
        }
        "landmark_castle_eco" => {
            // A tall, quiet cloister with a detached bell tower, paired votive lamps and stair.
            hall("monastery", 0.44, -0.28, 2.04, 2.32, 1.14);
            hall("keep_tower", -1.03, -0.92, 0.83, 0.97, 0.90);
            trim.stair(0.44, 0.93, 1.02);
            for x in [-0.38, 1.23] {
                trim.lamp(x, 1.09);
            }
            trim.wall(-1.08, 1.06, 0.58);
        }
        "landmark_castle_mil" => {
            // The academy has a raised lecture hall and two pennant towers around a clear axis.
            hall("university", 0., -0.52, 2.80, 1.89, 1.13);
            for sign in [-1., 1.] {
                hall("watch_tower", sign * 1.05, 0.98, 0.79, 0.88, 0.80);
                trim.standard(sign * 0.51, 0.67, 1.63, dye);
            }
            trim.stair(0., 0.48, 0.66);
        }
        "landmark_imperial_eco" => {
            // Three-sided exchange: a broad guild facade, covered wings and a waiting cart.
            hall("guild_hall", 0., -0.84, 3.78, 2.16, 1.28);
            for sign in [-1., 1.] {
                hall("market", sign * 1.25, 1.07, 1.34, 1.55, 0.57);
            }
            trim.stall(0., 0.64, 1.06, dye);
            court.goods("cart", -0.04, 1.46, 0.49);
        }
        "landmark_imperial_mil" => {
            hall("arsenal", 0., -0.85, 3.72, 2.18, 1.24);
            for sign in [-1., 1.] {
                hall("keep_tower", sign * 1.27, 1.01, 1.28, 1.42, 0.98);
                trim.standard(sign * 1.68, 1.82, 1.92, dye);
            }
            hall("stone_gate", 0., 1.24, 1.22, 1.12, 1.08);
        }
        _ => return None,
    }
    Some(court)
}

impl Court {
    fn goods(&mut self, key: &str, x: f32, z: f32, scale: f32) {
        let transform = Transform::from_xyz(x, 0., z).with_scale(Vec3::splat(scale));
        self.scenes.push((format!("models/v2/v2_{key}.glb"), transform));
    }
}

#[test]
fn age_compounds_keep_fittings_inside_the_plot_and_use_the_owners_halls() {
    for age in ["feudal", "castle", "imperial"] {
        for branch in ["eco", "mil"] {
            let id = format!("landmark_{age}_{branch}");
            let court = compose(&id, "east_asia", Vec3::X).expect("age landmark");
            let half = if age == "imperial" { 2.0 } else { 1.5 };
            assert!(court.scenes.iter().filter(|(path, _)| path.ends_with("_east_asia.glb")).count() >= 2);
            use bevy::mesh::VertexAttributeValues::Float32x3;
            let trim = court.trim.finish();
            let Some(Float32x3(points)) = trim.attribute(Mesh::ATTRIBUTE_POSITION) else { panic!("no trim: {id}") };
            let Some(Float32x3(normals)) = trim.attribute(Mesh::ATTRIBUTE_NORMAL) else { panic!("no normals: {id}") };
            assert!(!points.is_empty());
            assert_eq!(points.len(), normals.len());
            for &[x, y, z] in points {
                assert!(x.abs() <= half && z.abs() <= half && y >= 0., "{id}: {x}, {y}, {z}");
            }
            assert!(normals.iter().all(|&n| Vec3::from(n).is_normalized()), "{id}");
        }
    }
    assert!(compose("house", "east_asia", Vec3::X).is_none());
}
