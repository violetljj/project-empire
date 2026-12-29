//! Terrain scans, height mixing, paving and noise depend on geometry, the
//! camera footprint and painted masks, but not on current illumination.
//! Bake the entire visible heightfield (including ground under units).
//! Replay only its intersection with this frame's depth at full resolution.
use super::receipt::{Receipt, Verified};
use super::{Cameras, Id, Surface, modified, surface};
use crate::{opening::Candidate, terrain::TerrainMaterial};
use bevy::{
    core_pipeline::{Core3d, Core3dSystems, core_3d::Opaque3d},
    pbr::{
        DrawMaterial, SetMaterialBindGroup, SetMeshViewBindGroup, SetMeshViewBindingArrayBindGroup,
    },
    prelude::*,
    render::{
        Extract, ExtractSchedule, Render, RenderStartup, RenderSystems,
        render_phase::{
            Draw, DrawError, DrawFunctions, PhaseItem, RenderCommandState, TrackedRenderPass,
            ViewBinnedRenderPhases,
        },
        render_resource::*,
        renderer::{RenderContext, RenderDevice, ViewQuery},
        sync_world::MainEntity,
        view::ExtractedView,
    },
};
use std::{
    collections::HashMap,
    sync::atomic::{AtomicBool, Ordering::Relaxed},
};

pub(super) fn install(app: &mut SubApp) {
    if std::env::var("EMPIRE_GROUND_CACHE").as_deref() == Ok("0") {
        return;
    }
    track_ground(app);
    app.init_resource::<Inputs>()
        .init_resource::<Ground>()
        .add_systems(ExtractSchedule, extract)
        .add_systems(Render, prepare.in_set(RenderSystems::PrepareBindGroups))
        .add_systems(
            Core3d,
            capture
                .after(Core3dSystems::Prepass)
                .before(Core3dSystems::MainPass),
        );
}

// The opening gate also needs the direct draw receipt on uncached cameras.
// Register a single wrapper regardless of which plugin is installed first.
pub(crate) fn track_ground(app: &mut SubApp) {
    if !app.world().contains_resource::<Receipt<Opaque3d>>() {
        app.init_resource::<Receipt<Opaque3d>>()
            .add_systems(RenderStartup, wrap);
    }
}

type Tile = (
    Entity,
    GlobalTransform,
    AssetId<Mesh>,
    AssetId<TerrainMaterial>,
);

#[derive(Default, Resource)]
struct Inputs {
    tile: Option<Tile>,
    revision: u64,
    bed: Vec<[u8; 2]>,
}

// BA is the soil imprint left by trees. RG belongs to the continuously
// changing player veil, which is read in the lighting pass, never cached.
fn bed_changed(bed: &mut Vec<[u8; 2]>, rgba: &[u8]) -> bool {
    let samples = || rgba.as_chunks::<4>().0.iter().map(|px| [px[2], px[3]]);
    if bed.iter().copied().eq(samples()) {
        return false;
    }
    bed.clear();
    bed.extend(samples());
    true
}

type TerrainQuery = (
    Entity,
    &'static GlobalTransform,
    &'static Mesh3d,
    &'static MeshMaterial3d<TerrainMaterial>,
);
fn extract(
    query: Extract<Query<TerrainQuery>>,
    mats: Extract<Res<Assets<TerrainMaterial>>>,
    images: Extract<Res<Assets<Image>>>,
    mut updates: Extract<MessageReader<AssetEvent<Image>>>,
    mut meshes: Extract<MessageReader<AssetEvent<Mesh>>>,
    mut edits: Extract<MessageReader<AssetEvent<TerrainMaterial>>>,
    mut state: ResMut<Inputs>,
) {
    let Ok((entity, pose, mesh, material)) = query.single() else {
        state.tile = None;
        return;
    };
    let Some(mat) = mats.get(material.id()) else {
        state.tile = None;
        return;
    };
    let e = &mat.extension;
    let Some(bytes) = images.get(&e.fog).and_then(|image| image.data.as_deref()) else {
        state.tile = None;
        return;
    };
    let tile = (entity, *pose, mesh.id(), material.id());
    let mut changed = state.tile.as_ref() != Some(&tile);
    changed |= bed_changed(&mut state.bed, bytes);
    changed |= modified(&mut meshes, |id| id == mesh.id());
    changed |= modified(&mut edits, |id| id == material.id());
    changed |= modified(&mut updates, |id| {
        [
            &e.grass_c,
            &e.grass_n,
            &e.grass_orm,
            &e.dirt_c,
            &e.dirt_n,
            &e.dirt_orm,
            &e.forest_c,
            &e.forest_n,
            &e.forest_orm,
            &e.gravel_c,
            &e.gravel_n,
            &e.gravel_orm,
            &e.splat,
            &e.lattice,
            &e.streets,
        ]
        .iter()
        .any(|img| img.id() == id)
    });
    if changed {
        state.revision = state.revision.wrapping_add(1);
    }
    state.tile = Some(tile);
}

#[derive(PartialEq)]
struct Key(Entity, GlobalTransform, Mat4, Option<Mat4>, UVec4, Id, u64);

#[derive(Default, Resource)]
struct Ground {
    key: Option<Key>,
    active: Option<Entity>,
    pipelines: HashMap<Id, (Id, Id)>,
    surface: Option<Surface>,
    baking: AtomicBool,
    valid: AtomicBool,
    hits: u64,
    draws: u64,
}

fn prepare(
    views: Cameras,
    phases: Res<ViewBinnedRenderPhases<Opaque3d>>,
    functions: Res<DrawFunctions<Opaque3d>>,
    cache: Res<PipelineCache>,
    device: Res<RenderDevice>,
    (inputs, opening): (Res<Inputs>, Option<Res<Candidate>>),
    mut state: ResMut<Ground>,
) {
    state.active = None;
    let last = state.key.take();
    let Ok((entity, view)) = views.single() else {
        state.surface = None;
        return;
    };
    let Some((ground, ..)) = inputs.tile else {
        state.surface = None;
        return;
    };
    if view.viewport.xy() != UVec2::ZERO || view.clip_from_view.w_axis.w != 1.0 {
        return;
    }
    let Some(phase) = phases.get(&view.retained_view_entity) else {
        return;
    };
    // A custom draw not decorated by wrap() would use its regular attachments
    // inside the material pass. Leave the entire phase alone in that case.
    let material_draw = functions.read().id::<DrawMaterial>();
    if !phase.non_mesh_items.is_empty()
        || !phase.multidrawable_meshes.is_empty()
        || phase
            .batchable_meshes
            .keys()
            .chain(phase.unbatchable_meshes.keys())
            .any(|(key, _)| key.draw_function != material_draw)
    {
        return;
    }
    let Some(((key, _), bin)) = phase.batchable_meshes.iter().find(|(_, b)| {
        b.entities()
            .contains_key(&bevy::render::sync_world::MainEntity::from(ground))
    }) else {
        return;
    };
    let id = key.pipeline;
    if bin.entities().len() != 1 || cache.get_render_pipeline(id).is_none() {
        return;
    }
    let desc = cache.get_render_pipeline_descriptor(id);
    let Some(f) = &desc.fragment else {
        return;
    };
    if !f.shader_defs.contains(&"DEPTH_PREPASS".into())
        || !f.shader_defs.contains(&"NORMAL_PREPASS".into())
        || f.shader_defs.contains(&"BINDLESS".into())
        || desc.multisample.count != 1
    {
        return;
    }
    let (bake, light) = *state
        .pipelines
        .entry(id)
        .or_insert_with(|| surface::ground_pipelines(&cache, id));
    if cache.get_render_pipeline(bake).is_none() || cache.get_render_pipeline(light).is_none() {
        return;
    }
    // Queue the cache shaders in time, but keep the first actual terrain
    // passes on the direct path. Its receipt cannot count a hidden cache pass.
    if opening
        .as_deref()
        .and_then(Candidate::waiting_for)
        .is_some()
    {
        return;
    }
    state.key = Some(Key(
        entity,
        view.world_from_view,
        view.clip_from_view,
        view.clip_from_world,
        view.viewport,
        id,
        inputs.revision,
    ));
    // Use normal forward draws during continuous panning. Do not allocate
    // or fill a cache that will be obsolete before it can be read.
    if state.key != last {
        state.valid.store(false, Relaxed);
        return;
    }
    let size = view.viewport.zw();
    if state.surface.as_ref().is_none_or(|s| s.size != size) {
        state.surface = Some(Surface::new(&device, &cache, size, surface::GROUND_FORMATS));
        state.valid.store(false, Relaxed);
    }
    // DrawMesh can legitimately skip while GPU preprocessing is still
    // compiling. An empty draw is fine this frame, never as a cached bed.
    if !state.valid.load(Relaxed) && cache.waiting_pipelines().next().is_some() {
        return;
    }
    state.active = Some(entity);
    if state.valid.load(Relaxed) {
        state.hits += 1;
    } else {
        state.draws += 1;
    }
    if state.hits + state.draws == 1 || (state.hits + state.draws).is_multiple_of(600) {
        debug!("ground: reuse={} raster={}", state.hits, state.draws);
    }
}

fn capture(
    world: &World,
    view: ViewQuery<&'static ExtractedView>,
    state: Res<Ground>,
    phases: Res<ViewBinnedRenderPhases<Opaque3d>>,
    mut ctx: RenderContext,
) {
    let entity = view.entity();
    if state.active != Some(entity) || state.valid.load(Relaxed) {
        return;
    }
    let Some(phase) = phases.get(&view.into_inner().retained_view_entity) else {
        return;
    };
    let Some(s) = &state.surface else {
        return;
    };
    state.valid.store(
        s.raster(world, &mut ctx, phase, entity, &state.baking, 1),
        Relaxed,
    );
}

type Views = (
    SetMeshViewBindGroup<0>,
    SetMeshViewBindingArrayBindGroup<1>,
    SetMaterialBindGroup<3>,
);
struct Paint {
    base: Box<dyn Draw<Opaque3d>>,
    views: RenderCommandState<Opaque3d, Views>,
    checked: RenderCommandState<Opaque3d, Verified<DrawMaterial>>,
    waiting: Option<MainEntity>,
}

fn wrap(world: &mut World) {
    let views = RenderCommandState::new(world);
    let checked = RenderCommandState::new(world);
    let mut funcs = world.resource::<DrawFunctions<Opaque3d>>().write();
    let i = funcs.id::<DrawMaterial>().0 as usize;
    let base = funcs.draw_functions.remove(i);
    funcs.draw_functions.insert(
        i,
        Box::new(Paint {
            base,
            views,
            checked,
            waiting: None,
        }),
    );
}

impl Draw<Opaque3d> for Paint {
    fn prepare(&mut self, world: &World) {
        self.base.prepare(world);
        self.views.prepare(world);
        self.waiting = world
            .get_resource::<Candidate>()
            .and_then(Candidate::waiting_for);
        if self.waiting.is_some()
            || world
                .get_resource::<Ground>()
                .is_some_and(|g| g.baking.load(Relaxed))
        {
            self.checked.prepare(world);
        }
    }
    fn draw<'w>(
        &mut self,
        world: &'w World,
        pass: &mut TrackedRenderPass<'w>,
        view: Entity,
        item: &Opaque3d,
    ) -> Result<(), DrawError> {
        if self.waiting == Some(item.main_entity()) {
            return self.checked.draw(world, pass, view, item);
        }
        let Some(g) = world.get_resource::<Ground>() else {
            return self.base.draw(world, pass, view, item);
        };
        let id = item.batch_set_key.pipeline;
        let matches = g.active == Some(view) && g.key.as_ref().is_some_and(|k| k.5 == id);
        if g.baking.load(Relaxed) {
            if !matches {
                return Ok(());
            }
            let mut key = item.batch_set_key.clone();
            key.pipeline = g.pipelines[&id].0;
            return self.checked.draw(
                world,
                pass,
                view,
                &Opaque3d {
                    batch_set_key: key,
                    bin_key: item.bin_key.clone(),
                    representative_entity: item.representative_entity,
                    batch_range: item.batch_range.clone(),
                    extra_index: item.extra_index.clone(),
                },
            );
        }
        if !matches || !g.valid.load(Relaxed) {
            return self.base.draw(world, pass, view, item);
        }
        let cache = world.resource::<PipelineCache>();
        pass.set_render_pipeline(
            cache
                .get_render_pipeline(g.pipelines[&id].1)
                .expect("prepared terrain"),
        );
        self.views.draw(world, pass, view, item)?;
        pass.set_bind_group(2, &g.surface.as_ref().expect("active surface").group, &[]);
        pass.draw(0..3, 0..1);
        Ok(())
    }
}

#[test]
fn changing_sight_keeps_the_bed_but_a_felled_tree_invalidates_it() {
    let mut bed = vec![];
    assert!(bed_changed(&mut bed, &[0, 0, 23, 88]));
    assert!(!bed_changed(&mut bed, &[255, 133, 23, 88]));
    assert!(bed_changed(&mut bed, &[255, 133, 0, 0]));
    assert!(bed_changed(&mut bed, &[255, 133, 0, 0, 0, 0, 0, 0]));
}
