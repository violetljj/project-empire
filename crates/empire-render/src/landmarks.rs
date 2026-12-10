//! Age-up compounds for styles without a dedicated landmark GLB. The district is a single
//! actor: its halls, court and furnishings rise together and obey the same fog and ownership.
use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;
use bevy::world_serialization::{WorldAssetRoot, WorldInstanceReady};

use super::actors::v2_exists;
use super::feedback::BuildingModel;
use super::lab::{TEAM_COLOURS, Team};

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
        let material = StandardMaterial {
            perceptual_roughness: 0.81,
            double_sided: true,
            cull_mode: None,
            ..default()
        };
        children.spawn((Mesh3d(assets.add(court.trim.finish())), MeshMaterial3d(assets.add(material))));
    });
    info!("landmark {id} ({style}): local compound");
    Some(root.id())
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

#[derive(Default)]
struct Court {
    scenes: Vec<(String, Transform)>,
    trim: Trim,
}

// Each scene's base is centred at y=0. The first two ages use a 3×3 plot, imperial a 4×4.
// Keep each pad in its own bay to avoid coincident paving and flickering at shallow angles.
fn compose(id: &str, style: &str, dye: Vec3) -> Option<Court> {
    let mut court = Court::default();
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

// Bespoke fittings use one vertex-painted mesh for the entire plot, not an entity per plank.
// Colours are in linear light. All team cloth is dyed from the same palette as the native halls.
const WOOD: Vec3 = Vec3::new(0.18, 0.077, 0.031);
const BRASS: Vec3 = Vec3::new(0.73, 0.40, 0.105);
const STONE: Vec3 = Vec3::new(0.36, 0.30, 0.24);
const FLAX: Vec3 = Vec3::new(0.74, 0.61, 0.42);

#[derive(Default)]
struct Trim {
    positions: Vec<[f32; 3]>,
    normals: Vec<[f32; 3]>,
    colours: Vec<[f32; 4]>,
    indices: Vec<u32>,
}

impl Trim {
    fn face(&mut self, corners: [Vec3; 4], colour: Vec3) {
        let [a, b, _, d] = corners;
        let normal = (b - a).cross(d - a).normalize();
        let start = self.positions.len() as u32;
        for p in corners {
            self.positions.push(p.to_array());
            self.normals.push(normal.to_array());
            let shade = 0.64 + 0.36 * (p.y * 2.8).min(1.);
            self.colours.push((colour * shade).extend(1.).to_array());
        }
        self.indices.extend([0, 1, 2, 0, 2, 3].map(|i| i + start));
    }

    // Each course tapers to a bevel under the coping. Omit buried bottoms.
    fn course(&mut self, base: Vec3, size: Vec3, colour: Vec3) {
        let x = Vec3::X * (size.x * 0.5);
        let z = Vec3::Z * (size.z * 0.5);
        let top = base + Vec3::Y * size.y;
        let edge = (size.min_element() * 0.12).min(0.017);
        let bottom = [-x - z, -x + z, x + z, x - z];
        let cap = bottom.map(|v| top + v - Vec3::new(v.x.signum(), 0., v.z.signum()) * edge);
        for i in 0..4 {
            let j = (i + 1) % 4;
            let a = top + bottom[i] - Vec3::Y * edge;
            let b = top + bottom[j] - Vec3::Y * edge;
            self.face([base + bottom[i], base + bottom[j], b, a], colour);
            self.face([a, b, cap[j], cap[i]], colour * 1.17);
        }
        self.face(cap, colour);
    }

    fn stall(&mut self, x: f32, z: f32, width: f32, dye: Vec3) {
        for side in [-1., 1.] {
            for row in [-1., 1.] {
                let foot = Vec3::new(x + side * width * 0.44, 0., z + row * 0.237);
                self.course(foot, Vec3::new(0.053, 0.89 - row * 0.10, 0.053), WOOD);
            }
        }
        // Sagging canvas panels, each finished with a scalloped selvedge.
        let at = |u: f32, t: f32| {
            let sag = 0.065 * (u * std::f32::consts::PI).sin();
            Vec3::new(x + (u - 0.5) * width, 1.03 - 0.22 * t - sag - 0.18 * t * (1.0 - t), z - 0.30 + 0.60 * t)
        };
        for stripe in 0..7 {
            let (u, v) = (stripe as f32 / 7., (stripe + 1) as f32 / 7.);
            let cloth = if stripe % 2 == 0 { dye } else { FLAX };
            for (a, b) in [(0., 0.5), (0.5, 1.)] {
                self.face([at(u, a), at(u, b), at(v, b), at(v, a)], cloth);
            }
            let hem = |s: f32, fall: f32| at(s, 1.) - Vec3::Y * fall;
            let m = (u + v) * 0.5;
            self.face([hem(u, 0.08), hem(m, 0.12), at(m, 1.), at(u, 1.)], cloth * 0.81);
            self.face([hem(m, 0.12), hem(v, 0.08), at(v, 1.), at(m, 1.)], cloth * 0.81);
        }
    }

    fn standard(&mut self, x: f32, z: f32, height: f32, dye: Vec3) {
        let foot = Vec3::new(x, 0., z);
        self.course(foot, Vec3::new(0.20, 0.16, 0.20), STONE);
        self.course(foot + Vec3::Y * 0.16, Vec3::new(0.049, height - 0.16, 0.049), WOOD);
        self.course(foot + Vec3::Y * height, Vec3::new(0.075, 0.12, 0.075), BRASS);
        let reach = -x.signum() * 0.38;
        let cloth = |u: f32, v: f32| {
            let wave = (u * 5.0 + v * 0.74).sin();
            foot + Vec3::new(u * reach, height - 0.10 - v * (0.59 - u * 0.12), 0.066 * u * wave)
        };
        for stripe in 0..6 {
            let (a, b) = (stripe as f32 / 6., (stripe + 1) as f32 / 6.);
            for (lo, hi, colour) in [(0., 0.08, BRASS), (0.08, 0.91, dye), (0.91, 1., BRASS)] {
                self.face([cloth(a, lo), cloth(b, lo), cloth(b, hi), cloth(a, hi)], colour);
            }
        }
    }

    fn lamp(&mut self, x: f32, z: f32) {
        let foot = Vec3::new(x, 0., z);
        for (bottom, width, height, colour) in [
            (0., 0.25, 0.12, STONE), (0.12, 0.12, 0.52, STONE * 0.78),
            (0.64, 0.27, 0.08, WOOD), (0.72, 0.19, 0.23, BRASS),
            (0.95, 0.31, 0.07, WOOD), (1.02, 0.09, 0.09, BRASS),
        ] {
            self.course(foot + Vec3::Y * bottom, Vec3::new(width, height, width), colour);
        }
    }

    fn stair(&mut self, x: f32, z: f32, width: f32) {
        for i in 0..4 {
            let step = i as f32;
            let base = Vec3::new(x, 0., z + 0.134 * step);
            self.course(base, Vec3::new(width + 0.08 * step, 0.18 - step * 0.044, 0.133), STONE * (0.90 + step * 0.04));
        }
    }

    fn wall(&mut self, x: f32, z: f32, width: f32) {
        for (y, h, depth, colour) in [(0., 0.32, 0.16, STONE), (0.32, 0.09, 0.23, STONE * 1.23)] {
            self.course(Vec3::new(x, y, z), Vec3::new(width, h, depth), colour);
        }
    }

    fn finish(self) -> Mesh {
        Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD)
            .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.positions)
            .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, self.normals)
            .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.colours)
            .with_inserted_indices(Indices::U32(self.indices))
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
            assert!(!court.trim.positions.is_empty());
            for [x, y, z] in court.trim.positions {
                assert!(x.abs() <= half && z.abs() <= half && y >= 0., "{id}: {x}, {y}, {z}");
            }
            assert!(court.trim.normals.iter().all(|&n| Vec3::from(n).is_normalized()), "{id}");
        }
    }
    assert!(compose("house", "east_asia", Vec3::X).is_none());
}
