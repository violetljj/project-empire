//! Buildings that change model with a mechanic's state (main agent, TASK-274 part 4 contract).
//!
//! The 曦阳 sun pyramid grows a course for each stage consecrated: level L of the seat's temple shows
//! `v2_<key>_<style>_stage<L+1>`, stage 1 being the bare base. A 赤铁 foundry waiting for ore or
//! charcoal stands cold: `v2_<key>_<style>_cold`. State comes from the local seat's HUD payload
//! (`mechanics.temples`, `mechanics.chain.foundries`), so another seat's buildings keep their plain
//! model. A missing state model keeps the plain one, so the assets can land after this code.
use bevy::prelude::*;
use bevy::world_serialization::WorldAssetRoot;
use empire_client_core::HostRuntime;
use empire_contracts::generated::{DesktopHudFoundryStatus, DesktopHudMechanics};

use super::actors::{v2_exists, ActorMark};
use super::feedback::BuildingModel;
use super::lab::Team;

/// A building with state models: its plain model, the `v2_<key>_<style>` stem, and what it shows now.
#[derive(Component)]
pub(super) struct StateLook {
    plain: String,
    stem: String,
    path: String,
}

fn path(stem: &str, state: &str) -> String {
    format!("models/v2/v2_{stem}_{state}.glb")
}

/// The state look for a building of this key and style, when its set has any state model for it.
pub(super) fn look(key: &str, style: Option<&str>, plain: &str) -> Option<StateLook> {
    let stem = format!("{key}_{}", style?);
    let staged = ["stage1", "stage2", "cold"].iter().any(|state| v2_exists(&path(&stem, state)));
    staged.then(|| StateLook { plain: plain.to_owned(), stem, path: plain.to_owned() })
}

/// The model a building should show in its mechanic's current state.
fn wanted(look: &StateLook, id: u32, mechanics: Option<&DesktopHudMechanics>) -> String {
    let temple = mechanics.and_then(|m| m.temples.as_ref()).and_then(|t| t.iter().find(|t| t.entity_id == id));
    let cold = mechanics.and_then(|m| m.chain.as_ref()).and_then(|c| c.foundries.iter().find(|f| f.entity_id == id)).is_some_and(|f| {
        matches!(f.status, DesktopHudFoundryStatus::WaitingOre | DesktopHudFoundryStatus::WaitingCharcoal)
    });
    let state = match (temple, cold) {
        (Some(temple), _) => Some(format!("stage{}", temple.level.max(0) + 1)),
        (None, true) => Some("cold".to_owned()),
        _ => None,
    };
    state.map(|state| path(&look.stem, &state)).filter(|p| v2_exists(p)).unwrap_or_else(|| look.plain.clone())
}

/// Swap a building's model when its state changes; the new model is measured again for its marks.
pub(super) fn restate(
    mut commands: Commands,
    runtime: Option<Res<HostRuntime>>,
    assets: Res<AssetServer>,
    mut buildings: Query<(Entity, &ActorMark, &mut StateLook, &mut BuildingModel)>,
    teams: Query<&Team>,
) {
    let Some(runtime) = runtime else { return };
    let sample = runtime.sample_view();
    let mechanics = sample.current.mechanics.as_ref();
    for (root, mark, mut look, mut building) in &mut buildings {
        let path = wanted(&look, mark.id, mechanics);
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
        info!(target: "empire_client::render::state_models", "state models: {} now {path}", mark.id);
        look.path = path;
        building.model = fresh;
        building.height = None;
    }
}
