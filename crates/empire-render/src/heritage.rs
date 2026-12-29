//! Civic monuments are part of the building, not additional map entities.
//! Probe the loaded hall's actual masonry once, even if the player upgrades
//! the hall while paused. The stair, gate standard and public lane stay clear.
use crate::architecture::{Joinery, patina, relief::polish, surfaces};
use crate::battlefield::settlement::Plot;
use crate::feedback::{BuildingModel, Construction};
use bevy::gltf::GltfMaterialName;
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use std::collections::HashMap;

mod foundry;
mod landmarks;
mod metalwork;
mod rooflines;
mod survey;
mod tokens;
mod wardens;

use foundry::*;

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
        let mut kit = Casting::default();
        match self {
            Self::Monument => landmarks::carve(&mut kit, style),
            Self::Token => tokens::carve(&mut kit, style),
        }
        let mut mesh = kit.finish();
        polish(&mut mesh, false);
        // The castings are static and shared across seats. Deep relief
        // under a visor, a shield or a projecting cornice still needs
        // occlusion in shade, where no directional shadow reaches it.
        if self == Self::Monument {
            patina::bake(&mut mesh);
        }
        mesh
    }
}

#[derive(Component)]
struct Surveyed;

#[derive(Default)]
struct Workshop {
    sockets: HashMap<(AssetId<Mesh>, Order), Option<Transform>>,
    models: HashMap<(Order, Tradition), Handle<Mesh>>,
    crowns: HashMap<Tradition, Handle<Mesh>>,
    ridges: HashMap<(AssetId<Mesh>, Tradition), Option<Transform>>,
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
            .filter_map(|(mesh, slot)| {
                meshes
                    .get(&mesh.0)
                    .map(|m| (mesh.id(), m, slot.0 == "MAT_FORD"))
            })
            .max_by_key(|(_, m, _)| m.count_vertices());
        // The model (not the actor) owns the dedication. Replacing its
        // WorldAssetRoot removes both the survey stamp and the small sculpture.
        commands.entity(building.model).insert(Surveyed);
        let Some((source, mesh, ford)) = body else {
            continue;
        };
        let socket = *cache
            .sockets
            .entry((source, order))
            .or_insert_with(|| survey::place(mesh, plot.half / at.scale.xz(), order));
        // A crowded forecourt must not suppress the roof sign. Both are
        // local to the loaded model, so replacing a hall replaces both.
        let ridge = if order == Order::Monument {
            *cache
                .ridges
                .entry((source, style))
                .or_insert_with(|| rooflines::seat(mesh, style, ford))
        } else {
            None
        };
        if socket.is_none() && ridge.is_none() {
            continue;
        }
        // Use the same swatch as architectural reliefs. fog_scenery wraps
        // this handle in the battlefield's FoggedMaterial in PostUpdate.
        let relief = joinery
            .material
            .get_or_insert_with(|| materials.add(surfaces::material(&mut images)));
        let mut place = |handle: &Handle<Mesh>, transform| {
            commands.spawn((
                Mesh3d(handle.clone()),
                MeshMaterial3d(relief.clone()),
                transform,
                ChildOf(building.model),
            ));
        };
        if let Some(socket) = socket {
            let handle = cache
                .models
                .entry((order, style))
                .or_insert_with(|| meshes.add(order.sculpt(style)));
            place(handle, socket);
        }
        if let Some(ridge) = ridge {
            let handle = cache
                .crowns
                .entry(style)
                .or_insert_with(|| meshes.add(rooflines::carve(style)));
            place(handle, ridge);
        }
    }
}

// Measure to the outside face of the rim. A solid boss should have
// neither a pinhole nor the hidden inner wall of a ring.
fn hoop(k: &mut Casting, y: f32, z: f32, r: f32, width: f32, dye: Dye) {
    k.cut(dye, |mesh, pigment| {
        let at = Vec3::new(0., y, z);
        let c = Vec3::from(pigment);
        if width > r * 0.8 {
            mesh.dowel(at - Vec3::Z * width, at, r * 0.98, r, c);
        } else {
            mesh.hoop(at - Vec3::Z * (width * 0.5), r - width * 0.5, width, c);
        }
    });
}
