//! One-shot handoff from the rendered battlefield to the lobby. A running host,
//! a loaded GLB or a present from the empty lobby camera is not a playable frame.
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};

use bevy::{
    core_pipeline::core_3d::Opaque3d,
    prelude::*,
    render::{
        Extract, ExtractSchedule, Render, RenderApp, RenderSystems,
        render_phase::ViewBinnedRenderPhases,
        render_resource::PipelineCache,
        sync_world::MainEntity,
        view::{ExtractedView, ViewTarget, window::ExtractedWindow},
    },
    window::PrimaryWindow,
};
use empire_client_core::HostRuntime;

use crate::{actors::ActorMark, feedback::BuildingModel, terrain::TerrainMaterial};

#[derive(Resource, Clone, Default)]
pub struct OpeningFrame(Arc<AtomicBool>);

impl OpeningFrame {
    pub fn presented(&self) -> bool {
        self.0.load(Ordering::Acquire)
    }
}

/// Only the in-window lobby needs a handoff. Headless hosts have no surface.
pub fn watch(app: &mut App) {
    let Some(render) = app.get_sub_app_mut(RenderApp) else {
        return;
    };
    render
        .init_resource::<Candidate>()
        .add_systems(ExtractSchedule, extract)
        .add_systems(Render, confirm.after(RenderSystems::Render));
    app.init_resource::<OpeningFrame>();
}

#[derive(Resource, Default)]
struct Candidate {
    frame: Option<(OpeningFrame, MainEntity)>,
    consecutive: u8,
}

fn extract(
    signal: Extract<Option<Res<OpeningFrame>>>,
    host: Extract<Option<Res<HostRuntime>>>,
    terrain: Extract<Query<Entity, With<MeshMaterial3d<TerrainMaterial>>>>,
    actors: Extract<Query<(&ActorMark, Option<&BuildingModel>)>>,
    mut candidate: ResMut<Candidate>,
) {
    candidate.frame = None;
    let (Some(signal), Some(host)) = (signal.as_deref(), host.as_deref()) else {
        return;
    };
    let Ok(ground) = terrain.single() else {
        return;
    };
    let view = host.sample_view().current;
    let Some(player) = &view.player_view else {
        return;
    };
    // Check the actual local roster, not a hard-coded town centre or villager
    // count. Mobile camps and different starting parties must also work.
    let mut own = view
        .entities
        .iter()
        .filter(|e| e.owner_id == player.player_id)
        .peekable();
    if own.peek().is_none()
        || !own.all(|e| {
            actors.iter().any(|(mark, building)| {
                mark.id == e.id && building.is_none_or(|model| model.height.is_some())
            })
        })
    {
        return;
    }
    candidate.frame = Some((signal.clone(), ground.into()));
}

fn confirm(
    mut candidate: ResMut<Candidate>,
    windows: Query<&ExtractedWindow, With<PrimaryWindow>>,
    views: Query<(&ExtractedView, &ViewTarget)>,
    phases: Res<ViewBinnedRenderPhases<Opaque3d>>,
    cache: Res<PipelineCache>,
) {
    let Some((_, ground)) = candidate.frame else {
        candidate.consecutive = 0;
        return;
    };
    // The RTS camera uses NoIndirectDrawing. Require its actual terrain bin,
    // not the optional grove/ground cache (disabled on some quality settings).
    let presented = windows.single().is_ok_and(|window| {
        !window.needs_initial_present
            && window.swap_chain_texture_view.is_some()
            && window.swap_chain_texture.is_none()
    }) && cache.waiting_pipelines().next().is_none()
        && views.iter().any(|(view, target)| {
            target.needs_present()
                && phases.get(&view.retained_view_entity).is_some_and(|phase| {
                    phase.batchable_meshes.iter().any(|((key, _), bin)| {
                        bin.entities().contains_key(&ground)
                            && cache.get_render_pipeline(key.pipeline).is_some()
                    })
                })
        });
    // The first complete material pass can enqueue another shader variant.
    // Confirm on the following present, not on elapsed wall-clock time.
    candidate.consecutive = if presented {
        candidate.consecutive.saturating_add(1)
    } else {
        0
    };
    if candidate.consecutive == 2
        && let Some((signal, _)) = &candidate.frame
    {
        signal.0.store(true, Ordering::Release);
    }
}
