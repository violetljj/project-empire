//! House tiers (TASK-249 part 1): a house shows the level the resident city gives it.
//!
//! Tier 1 is the cottage or small ger, tier 2 the existing house models (three variants for the
//! west), tier 3 the two-storey house or the great ger with its horse-tail standard. The tier comes
//! from the host's city view, which covers the local seat's own houses; anyone else's house, and a
//! house the city has not ranked, keeps the tier-2 model. A missing tier model falls back to tier 2.
use bevy::prelude::*;
use bevy::world_serialization::WorldAssetRoot;
use empire_client_core::HostRuntime;

use super::actors::{v2_exists, ActorMark};
use super::feedback::BuildingModel;
use super::lab::Team;

/// What a house actor currently shows: its owner's architecture, the tier, and the model path.
#[derive(Component)]
pub(super) struct HouseLook {
    pub style: String,
    pub tier: Option<i32>,
    pub path: String,
}

/// The model for a house of this style at this tier, varied per entity id at tier 2.
pub(super) fn model(style: &str, tier: Option<i32>, id: u32) -> Option<String> {
    let path = |name: String| format!("models/v2/v2_{name}.glb");
    let base = path(format!("house_{style}"));
    let tiered = match tier {
        Some(1) => Some(path(format!("house_{style}_tier1"))),
        Some(3) => Some(path(format!("house_{style}_tier3"))),
        _ => match id % 3 {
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
        let Some(path) = model(&look.style, tier, mark.id) else { continue };
        if path == look.path {
            continue;
        }
        let team = teams.get(building.model).ok().map(|t| t.0);
        commands.entity(building.model).despawn();
        let fresh = commands.spawn((WorldAssetRoot(assets.load(GltfAssetLabel::Scene(0).from_asset(path.clone()))), Transform::IDENTITY)).id();
        if let Some(team) = team {
            commands.entity(fresh).insert(Team(team));
        }
        commands.entity(root).add_child(fresh);
        look.path = path;
        building.model = fresh;
        building.height = None;
        info!(target: "empire_client::render::houses", "houses: {} now tier {:?}", mark.id, tier);
    }
}
