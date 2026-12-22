//! One-shot handoff from the rendered battlefield to the lobby. A running host,
//! a loaded GLB or a present from the empty lobby camera is not a playable frame.
mod reload;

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
use empire_client_core::{BattlefieldMap, HostRuntime};

use crate::{
    actors::ActorMark, feedback::BuildingModel, grove::receipt::Receipt, terrain::TerrainMaterial,
};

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
    crate::grove::track_ground(render);
    render
        .init_resource::<Candidate>()
        .add_systems(ExtractSchedule, extract)
        .add_systems(
            Render,
            reload::retain_last_present
                .after(RenderSystems::ExtractCommands)
                .before(RenderSystems::CreateViews),
        )
        .add_systems(Render, confirm.after(RenderSystems::Render));
    if std::env::var("EMPIRE_PIPELINE_PROBE").as_deref() == Ok("1") {
        render.add_systems(Render, probe_queue.after(confirm));
    }
    // Loaded maps are published in PreUpdate. Observe the same replacement
    // as the actor and terrain builders, including when the match is paused.
    app.init_resource::<OpeningFrame>()
        .add_systems(Update, reload::handoff);
}

#[derive(Resource, Default)]
pub(crate) struct Candidate {
    frame: Option<(OpeningFrame, MainEntity)>,
    consecutive: u8,
    ground_ready: bool,
    cover: reload::Cover,
}

impl Candidate {
    pub(crate) fn waiting_for(&self) -> Option<MainEntity> {
        self.frame.as_ref().map(|(_, ground)| *ground)
    }
}

type Scene<'w> = (Option<Res<'w, HostRuntime>>, Option<Res<'w, BattlefieldMap>>);

fn extract(
    signal: Extract<Option<Res<OpeningFrame>>>,
    reload: Extract<Option<Res<reload::Reload>>>,
    scene: Extract<Scene>,
    terrain: Extract<Query<Entity, With<MeshMaterial3d<TerrainMaterial>>>>,
    actors: Extract<Query<(&ActorMark, Option<&BuildingModel>)>>,
    receipt: Res<Receipt<Opaque3d>>,
    mut candidate: ResMut<Candidate>,
) {
    let previous = candidate.frame.take();
    let (host, map) = &*scene;
    if candidate
        .cover
        .hold(host.as_deref(), map.as_deref(), reload.as_deref())
    {
        // Never certify the outgoing scene as the new one.
        return;
    }
    let signal = signal
        .as_deref()
        .or_else(|| reload.as_ref().map(|r| &r.signal));
    let (Some(signal), Some(host)) = (signal, host.as_deref()) else {
        return;
    };
    let Ok(ground) = terrain.single() else {
        return;
    };
    let ground = MainEntity::from(ground);
    let view = host.sample_view().current;
    let player_id = view.player_view.as_ref().map(|player| player.player_id);
    if previous.is_none_or(|(prior, tile)| tile != ground || !Arc::ptr_eq(&prior.0, &signal.0)) {
        candidate.consecutive = 0;
    }
    // Check the actual local roster, not a hard-coded town centre or villager
    // count. Mobile camps and different starting parties must also work.
    let mut own = view
        .entities
        .iter()
        .filter(|e| Some(e.owner_id) == player_id && e.hp_permille > 0 && e.death_tick.is_none())
        .peekable();
    // An eliminated seat in a replay may have no living actors left.
    if (reload.is_none() && own.peek().is_none())
        || !own.all(|e| {
            actors.iter().any(|(mark, building)| {
                mark.id == e.id && building.is_none_or(|model| model.height.is_some())
            })
        })
    {
        return;
    }
    receipt.begin(false);
    candidate.frame = Some((signal.clone(), ground));
}

fn confirm(
    mut candidate: ResMut<Candidate>,
    windows: Query<&ExtractedWindow, With<PrimaryWindow>>,
    views: Query<(&ExtractedView, &ViewTarget)>,
    phases: Res<ViewBinnedRenderPhases<Opaque3d>>,
    receipt: Res<Receipt<Opaque3d>>,
    cache: Res<PipelineCache>,
) {
    candidate.ground_ready = false;
    let Some((_, ground)) = candidate.frame else {
        candidate.consecutive = 0;
        return;
    };
    // The RTS camera uses NoIndirectDrawing. Require its actual terrain bin,
    // not the optional grove/ground cache (disabled on some quality settings).
    // A ready pipeline and a queued terrain bin can still cause DrawMesh
    // to return Skip while preprocess resources are being uploaded.
    candidate.ground_ready = receipt.complete(1)
        && windows.single().is_ok_and(|window| {
            !window.needs_initial_present
                && window.swap_chain_texture_view.is_some()
                && window.swap_chain_texture.is_none()
        })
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
    candidate.consecutive = if candidate.ground_ready && cache.waiting_pipelines().next().is_none()
    {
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

/// Separate scene upload / camera availability, the first real ground draw and
/// the shader tail. Read only: profiling must not change the hand-off criteria.
fn probe_queue(
    candidate: Res<Candidate>,
    cache: Res<PipelineCache>,
    mut last: Local<Option<(std::time::Instant, bool)>>,
) {
    use bevy::render::render_resource::{CachedPipelineState, PipelineDescriptor};
    if candidate.frame.is_none() {
        *last = None;
        return;
    }
    let first_complete = candidate.consecutive == 1;
    if !first_complete
        && last.is_some_and(|(stamp, ground)| {
            ground == candidate.ground_ready && stamp.elapsed().as_millis() < 500
        })
    {
        return;
    }
    *last = Some((std::time::Instant::now(), candidate.ground_ready));
    let mut total = 0;
    let mut pending = std::collections::BTreeMap::new();
    for cached in cache.pipelines() {
        total += 1;
        if matches!(cached.state, CachedPipelineState::Ok(_)) {
            continue;
        }
        let label = match &cached.descriptor {
            PipelineDescriptor::RenderPipelineDescriptor(p) => p.label.as_deref(),
            PipelineDescriptor::ComputePipelineDescriptor(p) => p.label.as_deref(),
            PipelineDescriptor::MeshPipelineDescriptor(p) => p.label.as_deref(),
        };
        *pending
            .entry(label.unwrap_or("unlabelled"))
            .or_insert(0_u32) += 1;
    }
    info!(
        "EMPIRE_PIPELINES threads={} ground={} total={} waiting={} pending={pending:?}",
        bevy::tasks::AsyncComputeTaskPool::get().thread_num(),
        candidate.ground_ready,
        total,
        cache.waiting_pipelines().count(),
    );
}
