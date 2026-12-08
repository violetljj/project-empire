//! Buildings that change model with a mechanic's state (main agent, TASK-274 part 4 contract).
//!
//! The 曦阳 sun pyramid grows a course for each stage consecrated: `Stage(n)` shows
//! `v2_<key>_<style>_stage<n>`, stage 1 being the bare base. A 赤铁 foundry waiting for ore or
//! charcoal stands cold: `v2_<key>_<style>_cold`. The state is the actor view's look (TASK-278), so
//! every viewer who can see the building sees it, and a building in fog keeps the look it had when last
//! seen. A missing state model keeps the plain one, so the assets can land after this code.
use bevy::prelude::*;
use bevy::world_serialization::WorldAssetRoot;
use empire_client_core::HostRuntime;
use empire_host::runner::ActorLook;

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
fn wanted(look: &StateLook, state: ActorLook) -> String {
    let state = match state {
        ActorLook::Stage(stage) => Some(format!("stage{}", stage.max(1))),
        ActorLook::Cold => Some("cold".to_owned()),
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
    let current = &sample.current;
    let seen = |id: u32| {
        let live = current.entities.binary_search_by_key(&id, |e| e.id).ok().map(|i| current.entities[i].look);
        live.or_else(|| current.remembered.iter().find(|r| r.id == id).map(|r| r.look))
    };
    for (root, mark, mut look, mut building) in &mut buildings {
        let Some(state) = seen(mark.id) else { continue };
        let path = wanted(&look, state);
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
