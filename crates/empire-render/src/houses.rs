//! House tiers (TASK-249 part 1): a house shows the level the resident city gives it.
//!
//! Tier 1 is the cottage or small ger, tier 2 the neighbourhood's trades and homes,
//! tier 3 the two-storey house or the great ger with its horse-tail standard. The tier comes
//! from the host's city view, which covers the local seat's own houses; anyone else's house, and a
//! house the city has not ranked, keeps the tier-2 model. A missing tier model falls back to tier 2.
use bevy::prelude::*;
use bevy::world_serialization::WorldAssetRoot;
use empire_client_core::HostRuntime;
use empire_contracts::generated::AgeId;

use super::actors::{v2_exists, ActorMark};
use super::feedback::BuildingModel;
use super::lab::Team;

mod borough;
mod rhythm;
pub(super) use rhythm::residential_lot;
pub(super) use borough::neighbour;

/// What a house actor currently shows: its owner's architecture, the tier, and the model path.
#[derive(Component)]
pub(super) struct HouseLook {
    pub style: String,
    pub tier: Option<i32>,
    pub lot: u32,
    pub path: String,
}

impl HouseLook {
    /// Lateral threshold offset, in milli-tiles, of the mesh actually on screen.
    pub(super) fn door_milli(&self) -> i16 {
        borough::door_milli(self)
    }

    pub(super) fn height_scale(&self) -> f32 {
        borough::height_scale(self)
    }
}

/// Stagger four two-tile bays across successive streets. Keep the trade and
/// the small variation in roof height independent of the order of construction.
pub(super) fn house_address(x: i32, z: i32) -> u32 {
    let row = z.div_euclid(2000).rem_euclid(4) as usize;
    let bay = (x.div_euclid(2000) + [0, 2, 3, 1][row]).rem_euclid(4) as u32;
    let hash = (x as u32).wrapping_mul(0x9e37_79b9) ^ (z as u32).wrapping_mul(0x85eb_ca6b);
    bay + 4 * ((hash ^ (hash >> 16)) % 5)
}

/// A three-tile market and the one across the lane occupy different bays.
pub(super) fn address(x: i32, z: i32) -> u32 {
    (x.div_euclid(3000) + 2 * z.div_euclid(3000) + 3).rem_euclid(5) as u32
}

pub(super) fn model(style: &str, tier: Option<i32>, id: u32, lot: u32) -> Option<String> {
    let path = |name: String| format!("models/v2/v2_{name}.glb");
    let base = path(format!("house_{style}"));
    // A partial install must still try the original household at this tier.
    if let Some(extra) = borough::alternate(style, tier, lot).filter(|p| v2_exists(p)) {
        return Some(extra);
    }
    let tiered = match tier {
        Some(1) => Some(path(format!("house_{style}_tier1"))),
        Some(3) => Some(path(format!("house_{style}_tier3"))),
        _ => match borough::middle(style, id, lot) {
            0 => None,
            k => Some(path(format!("house_{style}_v{}", k + 1))),
        },
    };
    tiered.filter(|p| v2_exists(p)).or_else(|| v2_exists(&base).then_some(base))
}

/// Swap a house's model when its tier changes. The new model is measured again for its marks.
pub(super) fn retier(
    mut commands: Commands,
    runtime: Option<Res<HostRuntime>>,
    assets: Res<AssetServer>,
    mut houses: Query<(Entity, &ActorMark, &mut HouseLook, &mut BuildingModel)>,
    teams: Query<&Team>,
) {
    let Some(runtime) = runtime else { return };
    let sample = runtime.sample_view();
    let city = &sample.current.city_entities;
    for (root, mark, mut look, mut building) in &mut houses {
        let tier = city.get(&mark.id).and_then(|c| c.house_tier);
        if tier == look.tier {
            continue;
        }
        look.tier = tier;
        let Some(path) = model(&look.style, tier, mark.id, look.lot) else { continue };
        if path == look.path {
            continue;
        }
        look.path = path;
        replace(&mut commands, &assets, &teams, root, &mut building, &look.path, look.height_scale());
        info!(target: "empire_client::render::houses", "houses: {} now tier {:?}", mark.id, tier);
    }
}

fn replace(
    commands: &mut Commands,
    assets: &AssetServer,
    teams: &Query<&Team>,
    root: Entity,
    building: &mut BuildingModel,
    path: &str,
    rise: f32,
) {
    let team = teams.get(building.model).ok().map(|t| t.0);
    commands.entity(building.model).despawn();
    let fresh = commands.spawn((
        WorldAssetRoot(assets.load(GltfAssetLabel::Scene(0).from_asset(path.to_owned()))),
        Transform::from_scale(Vec3::new(1., rise, 1.)),
    )).id();
    if let Some(team) = team {
        commands.entity(fresh).insert(Team(team));
    }
    commands.entity(root).add_child(fresh);
    building.model = fresh;
    building.height = None;
}

/// PlayerView only publishes the viewer's age. Never infer another seat's age from ours.
#[derive(Component)]
pub(super) struct TownHall {
    style: String,
    owner: i32,
    age: AgeId,
    pub path: String,
}

fn hall_path(style: &str, age: AgeId) -> String {
    let stem = format!("models/v2/v2_town_center_{style}");
    let ages: &[&str] = match age {
        AgeId::Dark => &[],
        AgeId::Feudal => &["feudal"],
        AgeId::Castle | AgeId::Imperial => &["castle", "feudal"],
    };
    ages.iter().map(|suffix| format!("{stem}_{suffix}.glb"))
        .find(|path| v2_exists(path)).unwrap_or_else(|| format!("{stem}_dark.glb"))
}

impl TownHall {
    pub fn new(style: &str, owner: i32, seat: Option<(i32, AgeId)>) -> Self {
        let age = seat.filter(|(id, _)| *id == owner).map_or(AgeId::Dark, |(_, age)| age);
        Self { style: style.to_owned(), owner, age, path: hall_path(style, age) }
    }
}

pub(super) fn advance_halls(
    mut commands: Commands,
    runtime: Option<Res<HostRuntime>>,
    assets: Res<AssetServer>,
    mut halls: Query<(Entity, &mut TownHall, &mut BuildingModel), Without<super::feedback::Construction>>,
    teams: Query<&Team>,
) {
    if halls.is_empty() { return; }
    let Some(runtime) = runtime else { return };
    let sample = runtime.sample_view();
    let Some(view) = sample.current.player_view.as_deref() else { return };
    for (root, mut hall, mut building) in &mut halls {
        if hall.owner != view.player_id || hall.age == view.age { continue; }
        hall.age = view.age;
        let path = hall_path(&hall.style, hall.age);
        if path != hall.path {
            replace(&mut commands, &assets, &teams, root, &mut building, &path, 1.);
            hall.path = path;
        }
    }
}
