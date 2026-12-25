//! Civic monuments are part of the building, not additional map entities.
//! Probe the loaded hall's actual masonry once, even if the player upgrades
//! the hall while paused. The stair, gate standard and public lane stay clear.
use crate::architecture::{Joinery, Kit, surfaces};
use crate::battlefield::settlement::Plot;
use crate::feedback::{BuildingModel, Construction};
use bevy::gltf::GltfMaterialName;
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use std::collections::HashMap;

mod landmarks;
mod metalwork;

mod survey;
mod tokens;

use crate::architecture::relief::polish;

pub(crate) fn install(app: &mut App) {
    app.add_systems(Update, dedicate.after(crate::feedback::raise_buildings));
}

#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
enum Tradition {
    Aegis,
    Jade,
    Steppe,
    North,
    Oasis,
    Sun,
    Purple,
    Forge,
}

impl Tradition {
    fn read(style: &str) -> Option<Self> {
        Some(match style {
            "west_europe" => Self::Aegis,
            "east_asia" => Self::Jade,
            "steppe_nomad" => Self::Steppe,
            "nordic_viking" => Self::North,
            "desert_oasis" => Self::Oasis,
            "meso_sun" => Self::Sun,
            "byzantine_med" => Self::Purple,
            "ironforge_guild" => Self::Forge,
            _ => return None,
        })
    }
}

#[derive(Clone, Copy, Debug, Eq, Hash, PartialEq)]
enum Order {
    Monument,
    Token,
}

impl Order {
    fn at(plot: &Plot) -> Option<Self> {
        if plot.court() || plot.half.min_element() < 1. {
            return None;
        }
        match plot.role() {
            "town_center" => Some(Self::Monument),
            "castle"
            | "university"
            | "monastery"
            | "guild_hall"
            | "treasury_vault"
            | "sun_pyramid"
            | "chapter_house"
            | "caravanserai_palace"
            | "guild_armory"
            | "bellows_foundry"
            | "obsidian_forge"
            | "aqueduct_cistern"
            | "khan_ger_fort" => Some(Self::Token),
            _ => None,
        }
    }

    fn sculpt(self, style: Tradition) -> Mesh {
        let mut kit = Kit::default();
        match self {
            Self::Monument => landmarks::carve(&mut kit, style),
            Self::Token => tokens::carve(&mut kit, style),
        }
        let mut mesh = kit.finish();
        polish(&mut mesh, false);
        mesh
    }
}

#[derive(Component)]
struct Surveyed;

#[derive(Default)]
struct Workshop {
    sockets: HashMap<(AssetId<Mesh>, Order), Option<Transform>>,
    models: HashMap<(Order, Tradition), Handle<Mesh>>,
}

type Swatches<'a> = (
    ResMut<'a, Joinery>,
    ResMut<'a, Assets<StandardMaterial>>,
    ResMut<'a, Assets<Image>>,
);
type Shell<'a> = (&'a Mesh3d, &'a GltfMaterialName);

fn dedicate(
    mut commands: Commands,
    field: Option<Res<BattlefieldMap>>,
    buildings: Query<(&BuildingModel, &Plot), Without<Construction>>,
    (models, children, shells): (
        Query<&Transform, Without<Surveyed>>,
        Query<&Children>,
        Query<Shell>,
    ),
    mut meshes: ResMut<Assets<Mesh>>,
    (mut joinery, mut materials, mut images): Swatches,
    mut cache: Local<Workshop>,
) {
    let Some(field) = field else { return };
    for (building, plot) in &buildings {
        let Some(order) = Order::at(plot) else {
            continue;
        };
        let Ok(at) = models.get(building.model) else {
            continue;
        };
        if building.height.is_none() || at.scale.min_element() < 0.1 {
            continue;
        }
        let Some(style) = field
            .seats
            .iter()
            .find(|s| s.player_id == plot.owner)
            .and_then(|s| s.architecture_style.as_deref())
            .and_then(Tradition::read)
        else {
            continue;
        };
        let body = children
            .iter_descendants(building.model)
            .filter_map(|e| shells.get(e).ok())
            .filter(|(_, slot)| matches!(slot.0.as_str(), "MAT_BUILDING_ATLAS" | "MAT_FORD"))
            .filter_map(|(mesh, _)| meshes.get(&mesh.0).map(|m| (mesh.id(), m)))
            .max_by_key(|(_, m)| m.count_vertices());
        // The model (not the actor) owns the dedication. Replacing its
        // WorldAssetRoot removes both the survey stamp and the small sculpture.
        commands.entity(building.model).insert(Surveyed);
        let Some((source, mesh)) = body else { continue };
        let Some(socket) = *cache
            .sockets
            .entry((source, order))
            .or_insert_with(|| survey::place(mesh, plot.half / at.scale.xz(), order))
        else {
            continue;
        };
        let handle = cache
            .models
            .entry((order, style))
            .or_insert_with(|| meshes.add(order.sculpt(style)));
        // Use the same swatch as architectural reliefs. fog_scenery wraps
        // this handle in the battlefield's FoggedMaterial in PostUpdate.
        let relief = joinery
            .material
            .get_or_insert_with(|| materials.add(surfaces::material(&mut images)));
        commands.spawn((
            Mesh3d(handle.clone()),
            MeshMaterial3d(relief.clone()),
            socket,
            ChildOf(building.model),
        ));
    }
}

type Dye = [f32; 3];
const ASH: Dye = [0.213, 0.191, 0.157];
const MARBLE: Dye = [0.79, 0.701, 0.526];
const GOLD: Dye = [0.92, 0.479, 0.085];
const BRONZE: Dye = [0.409, 0.176, 0.044];
const BARK: Dye = [0.125, 0.051, 0.022];
const IRON: Dye = [0.074, 0.089, 0.102];
const JADE: Dye = [0.025, 0.322, 0.283];
const RED: Dye = [0.622, 0.05, 0.019];
const BLUE: Dye = [0.065, 0.154, 0.345];

// A raised band on a face, in the local XY plane. Empty centres stay
// transparent, e.g. through the hoops and axles of the guild cog.
fn hoop(k: &mut Kit, y: f32, z: f32, r: f32, width: f32, dye: Dye) {
    let point = |i: usize, r: f32, dz: f32| {
        let (s, c) = (i as f32 * std::f32::consts::TAU / 20.).sin_cos();
        [s * r, y + c * r, z + dz]
    };
    for i in 0..20 {
        let j = i + 1;
        let a = point(i, r, 0.);
        let b = point(j, r, 0.);
        let c = point(i, r - width, 0.);
        let d = point(j, r - width, 0.);
        k.face(&[a, c, d, b], dye);
        k.face(&[b, point(j, r, -width), point(i, r, -width), a], dye);
        k.face(
            &[
                c,
                point(i, r - width, -width),
                point(j, r - width, -width),
                d,
            ],
            dye,
        );
    }
}
