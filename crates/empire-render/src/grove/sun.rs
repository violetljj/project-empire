//! Cache just the static tree casters in the busiest directional cascade.
//! Never reuse a lit frame: actors, moving props, buildings, contact and the
//! other cascades are drawn normally. A pan uses direct draws until the
//! projection and the complete caster set are both stable.
use super::{
    Cameras, Forest, Frame,
    receipt::{Receipt, Submitted},
};
use bevy::{
    core_pipeline::Core3d,
    pbr::{
        DrawDepthOnlyPrepass, DrawPrepass, LightEntity, Shadow, ViewLightEntities,
        per_view_shadow_pass,
    },
    prelude::*,
    render::{
        Render, RenderStartup, RenderSystems,
        render_phase::{
            Draw, DrawError, DrawFunctions, PhaseItem, RenderCommandState, TrackedRenderPass,
            ViewBinnedRenderPhases,
        },
        render_resource::*,
        renderer::{RenderContext, RenderDevice, ViewQuery},
        sync_world::MainEntity,
        view::{ExtractedView, NoIndirectDrawing},
    },
};
use std::{
    collections::HashSet,
    sync::atomic::{AtomicBool, Ordering::Relaxed},
};

mod map;
use map::{Map, Pipelines};

// Same crossover as the per-view test below. A light cannot see more
// static instances than exist in the entire scene.
const MIN_CASTERS: usize = 128;

pub(super) fn install(app: &mut App) {
    if std::env::var("EMPIRE_FOREST_REFERENCE").as_deref() == Ok("1") {
        return;
    }
    map::shaders(app);
    app.sub_app_mut(bevy::render::RenderApp)
        .init_resource::<Cache>()
        .init_resource::<Receipt<Shadow>>()
        .add_systems(RenderStartup, wrap)
        .add_systems(Render, prepare.in_set(RenderSystems::PrepareBindGroups))
        .add_systems(
            Core3d,
            capture
                .after(bevy::pbr::early_gpu_preprocess)
                .before(per_view_shadow_pass::<false>),
        );
}

#[derive(Default, Resource)]
struct Cache {
    key: Option<Frame>,
    pipes: Option<Pipelines>,
    map: Option<Map>,
    active: Option<Entity>,
    members: HashSet<MainEntity>,
    baking: AtomicBool,
    ready: AtomicBool,
    drawn: AtomicBool,
}

fn prepare(
    views: Query<(Entity, &ExtractedView, &LightEntity), With<NoIndirectDrawing>>,
    cameras: Cameras,
    phases: Res<ViewBinnedRenderPhases<Shadow>>,
    funcs: Res<DrawFunctions<Shadow>>,
    forest: Res<Forest>,
    (cache, device): (Res<PipelineCache>, Res<RenderDevice>),
    mut state: ResMut<Cache>,
) {
    state.active = None;
    let last = state.key.take();
    if forest.static_ids.len() < MIN_CASTERS {
        return;
    }
    let pipes = state.pipes.get_or_insert_with(|| Pipelines::new(&cache));
    if cameras.single().is_err()
        || !pipes.ready(&cache)
        || cache.waiting_pipelines().next().is_some()
    {
        return;
    }
    let draws = funcs.read();
    let allowed = [
        draws.id::<DrawPrepass>(),
        draws.id::<DrawDepthOnlyPrepass>(),
    ];
    for (entity, view, light) in &views {
        if !matches!(light, LightEntity::Directional { .. })
            || view.target_format != TextureFormat::Depth32Float
            || view.viewport.xy() != UVec2::ZERO
            || !map::supported(view.viewport.zw())
            || view.clip_from_view.w_axis.w != 1.0
        {
            continue;
        }
        let Some(phase) = phases.get(&view.retained_view_entity) else {
            continue;
        };
        // During capture every draw must pass through the wrapper, even a
        // dynamic batch that would otherwise contribute to the saved depth.
        if !phase.multidrawable_meshes.is_empty()
            || !phase.non_mesh_items.is_empty()
            || phase
                .batchable_meshes
                .keys()
                .chain(phase.unbatchable_meshes.keys())
                .any(|(key, _)| !allowed.contains(&key.draw_function))
        {
            continue;
        }
        let mut visible = vec![];
        let mut bins = vec![];
        for ((key, _), bin) in &phase.batchable_meshes {
            let instances = bin.entities();
            if !instances.keys().all(|e| forest.static_ids.contains(e)) {
                continue;
            }
            if cache.get_render_pipeline(key.pipeline).is_none() {
                state.key = None;
                return;
            }
            // A moving vertex or view-dependent dither is not described
            // by the extracted rigid transform and material.
            let vertex = &cache.get_render_pipeline_descriptor(key.pipeline).vertex;
            if ["SKINNED", "MORPH_TARGETS", "VISIBILITY_RANGE_DITHER"]
                .iter()
                .any(|&flag| vertex.shader_defs.contains(&flag.into()))
            {
                continue;
            }
            visible.extend(instances.keys().copied());
            bins.push((key.pipeline, key.material_bind_group_index, instances.len()));
        }
        // A full-size depth replay is not worthwhile for a few isolated trees.
        if visible.len() < MIN_CASTERS
            || state
                .key
                .as_ref()
                .is_some_and(|k| k.visible.len() >= visible.len())
        {
            continue;
        }
        state.key = Some(Frame {
            entity,
            transform: view.world_from_view,
            clip: view.clip_from_view,
            combined: view.clip_from_world,
            viewport: view.viewport,
            revision: forest.revision,
            bins,
            visible,
        });
    }
    let Some(size) = state.arm(last) else { return };
    if state.map.as_ref().is_none_or(|m| m.size != size) {
        state.map = Some(Map::new(&device, &cache, size));
        state.ready.store(false, Relaxed);
    }
}

impl Cache {
    // No reprojection: a different texel grid or a different set of
    // instances invalidates the map, even if the tree count is unchanged.
    fn arm(&mut self, previous: Option<Frame>) -> Option<UVec2> {
        if self.key != previous {
            self.ready.store(false, Relaxed);
            return None;
        }
        let key = self.key.as_ref()?;
        if !self.ready.load(Relaxed) {
            self.members.clear();
            self.members.extend(key.visible.iter().copied());
        }
        self.active = Some(key.entity);
        self.drawn.store(false, Relaxed);
        Some(key.viewport.zw())
    }
}

fn capture(
    world: &World,
    camera: ViewQuery<&'static ViewLightEntities>,
    views: Query<&ExtractedView>,
    state: Res<Cache>,
    phases: Res<ViewBinnedRenderPhases<Shadow>>,
    mut ctx: RenderContext,
) {
    let Some(entity) = state.active else { return };
    if state.ready.load(Relaxed) || !camera.into_inner().lights.contains(&entity) {
        return;
    }
    let Ok(view) = views.get(entity) else { return };
    let Some(phase) = phases.get(&view.retained_view_entity) else {
        return;
    };
    let Some(map) = &state.map else { return };
    let mut pass = ctx.begin_tracked_render_pass(RenderPassDescriptor {
        label: Some("static tree shadows"),
        color_attachments: &[],
        depth_stencil_attachment: Some(RenderPassDepthStencilAttachment {
            view: &map.depth,
            depth_ops: Some(Operations {
                load: LoadOp::Clear(0.0),
                store: StoreOp::Store,
            }),
            stencil_ops: None,
        }),
        ..default()
    });
    let receipt = world.resource::<Receipt<Shadow>>();
    receipt.begin(true);
    state.baking.store(true, Relaxed);
    let result = phase.render(&mut pass, world, entity);
    state.baking.store(false, Relaxed);
    drop(pass);
    let complete = result.is_ok() && receipt.complete(state.members.len());
    if complete {
        map.classify(
            &mut ctx,
            world.resource::<PipelineCache>(),
            state.pipes.as_ref().expect("prepared pipelines"),
        );
    }
    state.ready.store(complete, Relaxed);
    debug!(
        "tree shadow capture: instances={} complete={complete}",
        state.members.len()
    );
}

fn wrap(world: &mut World) {
    let tested: Box<dyn Draw<Shadow>> = Box::new(RenderCommandState::<
        Shadow,
        (DrawPrepass, Submitted),
    >::new(world));
    let opaque: Box<dyn Draw<Shadow>> = Box::new(RenderCommandState::<
        Shadow,
        (DrawDepthOnlyPrepass, Submitted),
    >::new(world));
    let mut funcs = world.resource::<DrawFunctions<Shadow>>().write();
    for (id, checked) in [
        (funcs.id::<DrawPrepass>(), tested),
        (funcs.id::<DrawDepthOnlyPrepass>(), opaque),
    ] {
        let i = id.0 as usize;
        let base = funcs.draw_functions.remove(i);
        funcs
            .draw_functions
            .insert(i, Box::new(Caster { base, checked }));
    }
}

struct Caster {
    base: Box<dyn Draw<Shadow>>,
    checked: Box<dyn Draw<Shadow>>,
}
impl Draw<Shadow> for Caster {
    fn prepare(&mut self, world: &World) {
        self.base.prepare(world);
        if world.resource::<Cache>().baking.load(Relaxed) {
            self.checked.prepare(world);
        }
    }
    fn draw<'w>(
        &mut self,
        world: &'w World,
        pass: &mut TrackedRenderPass<'w>,
        view: Entity,
        item: &Shadow,
    ) -> Result<(), DrawError> {
        let s = world.resource::<Cache>();
        if s.active != Some(view) {
            return self.base.draw(world, pass, view, item);
        }
        let tree = s.members.contains(&item.main_entity());
        if s.baking.load(Relaxed) {
            return if tree {
                self.checked.draw(world, pass, view, item)
            } else {
                Ok(())
            };
        }
        if !tree || !s.ready.load(Relaxed) {
            return self.base.draw(world, pass, view, item);
        }
        if !s.drawn.swap(true, Relaxed) {
            let cache = world.resource::<PipelineCache>();
            s.map.as_ref().expect("prepared map").replay(
                pass,
                cache,
                s.pipes.as_ref().expect("prepared pipelines"),
            );
        }
        Ok(())
    }
}

#[test]
fn a_new_caster_cannot_inherit_the_old_casters_shadow() {
    let mut world = World::new();
    let [a, b] = std::array::from_fn(|_| MainEntity::from(world.spawn_empty().id()));
    let frame = |tree| Frame {
        entity: Entity::PLACEHOLDER,
        transform: GlobalTransform::IDENTITY,
        clip: Mat4::IDENTITY,
        combined: Some(Mat4::IDENTITY),
        viewport: UVec4::new(0, 0, 4096, 4096),
        revision: 1,
        bins: vec![],
        visible: vec![tree],
    };
    let mut s = Cache {
        key: Some(frame(a)),
        ..default()
    };
    assert_eq!(s.arm(None), None);
    assert_eq!(s.arm(Some(frame(a))), Some(UVec2::splat(4096)));
    assert!(s.members.contains(&a));
    s.ready.store(true, Relaxed);
    s.active = None;
    s.key = Some(frame(b));
    assert_eq!(s.arm(Some(frame(a))), None);
    assert!(!s.ready.load(Relaxed));
    assert_eq!(s.active, None);
    assert!(s.arm(Some(frame(b))).is_some());
    assert_eq!(s.members, HashSet::from([b]));
}
