//! A depth-tested surface cache, not a cached picture. The prepass rasterizes
//! the nearest intact leaf once. Moving actors, SSAO, shadows and the veil
//! always use the *current* frame; no reprojection or history sampling.
use super::fog_material::{FoggedMaterial, LEAF_DEPTH};
use bevy::{
    core_pipeline::{
        Core3d, Core3dSystems,
        core_3d::AlphaMask3d,
        prepass::{AlphaMask3dPrepass, ViewPrepassTextures},
    },
    prelude::*,
    render::{
        Extract, ExtractSchedule, Render, RenderApp, RenderStartup, RenderSystems,
        render_phase::ViewBinnedRenderPhases,
        render_resource::{CachedRenderPipelineId as Id, PipelineCache},
        renderer::RenderDevice,
        sync_world::MainEntity,
        view::{ExtractedView, NoIndirectDrawing},
    },
};
use std::sync::atomic::{AtomicBool, Ordering::Relaxed};
mod draw;
mod pins;
mod ground;
pub(crate) mod receipt;
pub(crate) use ground::track_ground;
mod sun;
mod surface;
use surface::{Pipelines, Surface};

pub(super) fn install(app: &mut App) {
    if super::scene() != super::Scene::Battlefield
        || std::env::var("EMPIRE_GROVE").as_deref() == Ok("0")
        || app.get_sub_app(RenderApp).is_none()
    {
        return;
    }
    surface::shaders(app);
    sun::install(app);
    let render = app.sub_app_mut(RenderApp);
    ground::install(render);
    render
        .init_resource::<Forest>()
        .init_resource::<Grove>()
        .init_resource::<receipt::Receipt<AlphaMask3dPrepass>>()
        .init_resource::<Pipelines>()
        .add_systems(RenderStartup, draw::install)
        .add_systems(ExtractSchedule, extract)
        .add_systems(Render, prepare.in_set(RenderSystems::PrepareBindGroups))
        // A camera cut can reorder the visible instance buffers. Capture
        // after this view's transforms are written, or the cache keeps the
        // previous view's crowns over unrelated buildings until the next cut.
        .add_systems(
            Core3d,
            draw::capture
                .after(bevy::pbr::early_gpu_preprocess)
                .before(Core3dSystems::Prepass),
        );
}

// Compare inputs, not a clock, tick or approximate camera tolerance.
// In particular an opened sight line changes the material even when the
// tree entity survives, and felling can change a neighbour's mesh.
#[derive(PartialEq)]
struct Leaf(
    Entity,
    GlobalTransform,
    AssetId<Mesh>,
    AssetId<FoggedMaterial>,
);

#[derive(Default, Resource)]
struct Forest {
    leaves: Vec<Leaf>,
    static_ids: std::collections::HashSet<MainEntity>,
    meshes: std::collections::HashSet<AssetId<Mesh>>,
    materials: std::collections::HashSet<AssetId<FoggedMaterial>>,
    images: std::collections::HashSet<AssetId<Image>>,
    revision: u64,
    compatible: bool,
}

fn modified<T: Asset>(
    events: &mut MessageReader<AssetEvent<T>>,
    used: impl Fn(AssetId<T>) -> bool,
) -> bool {
    events.read().fold(false, |dirty, event| match *event {
        AssetEvent::Modified { id } | AssetEvent::Removed { id } | AssetEvent::Added { id } => {
            dirty || used(id)
        }
        _ => dirty,
    })
}

type Trees = (
    Entity,
    &'static GlobalTransform,
    &'static Mesh3d,
    &'static MeshMaterial3d<FoggedMaterial>,
);

fn extract(
    trees: Extract<Query<Trees>>,
    materials: Extract<Res<Assets<FoggedMaterial>>>,
    mut images: Extract<MessageReader<AssetEvent<Image>>>,
    mut meshes: Extract<MessageReader<AssetEvent<Mesh>>>,
    mut edits: Extract<MessageReader<AssetEvent<FoggedMaterial>>>,
    (mut forest, mut next): (ResMut<Forest>, Local<Vec<Leaf>>),
    mut changes: Extract<pins::Changes>,
) {
    // An unrelated material may just have become a new leaf material.
    let material_events = !edits.is_empty();
    // Moving cloth, debris and the live fog image also send asset events.
    // Check the previous revision's dependencies once per event instead
    // of walking the forest for each one. New dependencies necessarily
    // change either a leaf tuple or one of its materials.
    let mut changed = modified(&mut edits, |id| forest.materials.contains(&id));
    changed |= modified(&mut meshes, |id| forest.meshes.contains(&id));
    changed |= modified(&mut images, |id| forest.images.contains(&id));
    changed |= changes.gap();
    let moved = changes.moved(&forest, &materials);
    if !changed && !material_events && !moved && forest.revision != 0 {
        return;
    }
    next.clear();
    let mut compatible = true;
    let mut shared = None;
    for (entity, transform, mesh, material) in &trees {
        let Some(mat) = materials.get(material.id()) else {
            continue;
        };
        if mat.extension.params.cut != Vec4::NEG_Y {
            if mat.extension.params.map.z == crate::canopy::soil::BARK
                && mat.extension.params.cut == Vec4::ZERO
                && matches!(mat.base.alpha_mode, AlphaMode::Opaque)
            {
                next.push(Leaf(entity, *transform, mesh.id(), material.id()));
            }
            continue;
        }
        let m = &mat.base;
        // Colour and emission are per texel. Only share the remaining PBR
        // constants and fog bindings if they really are the same.
        let key = (
            m.perceptual_roughness,
            m.reflectance,
            m.metallic,
            m.emissive_exposure_weight,
            mat.extension.params.map,
            mat.extension.fog.id(),
        );
        compatible &= *shared.get_or_insert(key) == key;
        next.push(Leaf(entity, *transform, mesh.id(), material.id()));
    }
    if changed || forest.leaves != *next {
        forest.static_ids.clear();
        forest.materials.clear();
        forest.meshes.clear();
        forest.images.clear();
        for Leaf(entity, _, mesh, mat) in next.iter() {
            forest.static_ids.insert(MainEntity::from(*entity));
            forest.meshes.insert(*mesh);
            if forest.materials.insert(*mat)
                && let Some(texture) = materials
                    .get(*mat)
                    .and_then(|m| m.base.base_color_texture.as_ref())
            {
                forest.images.insert(texture.id());
            }
        }
        std::mem::swap(&mut forest.leaves, &mut next);
        forest.revision = forest.revision.wrapping_add(1);
    }
    forest.compatible = compatible && shared.is_some();
}

#[derive(PartialEq)]
struct Frame {
    entity: Entity,
    transform: GlobalTransform,
    clip: Mat4,
    combined: Option<Mat4>,
    viewport: UVec4,
    revision: u64,
    bins: Vec<(Id, Option<u32>, usize)>,
    visible: Vec<MainEntity>,
}

// A reveal, a new render layer or a visibility swap can replace a tree
// without changing the total count, camera or any transform. Verify both
// phases actually contain the same instances. Do not hash or quantize.
fn same_instances(depth: &mut [MainEntity], colour: &mut [MainEntity]) -> bool {
    if depth.is_empty() || depth.len() != colour.len() {
        return false;
    }
    if depth == colour {
        return true;
    }
    depth.sort_unstable();
    colour.sort_unstable();
    depth == colour
}

#[derive(Default, Resource)]
struct Grove {
    frame: Option<Frame>,
    surface: Option<Surface>,
    active: Option<Entity>,
    source: Option<(Id, Id)>,
    baking: AtomicBool,
    valid: AtomicBool,
    depth_drawn: AtomicBool,
    lit: AtomicBool,
    hits: u64,
    misses: u64,
    frames: u64,
}

impl Grove {
    fn invalidate(&mut self) {
        self.active = None;
        self.frame = None;
        self.valid.store(false, Relaxed);
    }

    // During a pan each surface would be obsolete before its first reuse.
    // Draw the original meshes until the camera and both phases repeat.
    fn repeated(&mut self, frame: Frame) -> bool {
        if self.frame.as_ref() == Some(&frame) {
            return true;
        }
        self.invalidate();
        self.frame = Some(frame);
        false
    }
}

// Only direct, single-view depth cameras are eligible. If a material
// pipeline is still compiling, first use the ordinary draws for the whole
// frame. Never mix an old surface with a newly loaded bin.
type Cameras<'w, 's> = Query<
    'w,
    's,
    (Entity, &'static ExtractedView),
    (With<ViewPrepassTextures>, With<NoIndirectDrawing>),
>;

fn prepare(
    views: Cameras,
    (pre, functions): (
        Res<ViewBinnedRenderPhases<AlphaMask3dPrepass>>,
        Res<bevy::render::render_phase::DrawFunctions<AlphaMask3dPrepass>>,
    ),
    main: Res<ViewBinnedRenderPhases<AlphaMask3d>>,
    (cache, device): (Res<PipelineCache>, Res<RenderDevice>),
    forest: Res<Forest>,
    mut pipes: ResMut<Pipelines>,
    mut state: ResMut<Grove>,
) {
    state.frames += 1;
    let trace = state.frames % 300 == 144;
    let Ok((entity, view)) = views.single() else {
        if trace {
            debug!("grove: eligible cameras={}", views.iter().count());
        }
        state.invalidate();
        state.surface = None;
        return;
    };
    let id = &view.retained_view_entity;
    let (Some(pre), Some(main)) = (pre.get(id), main.get(id)) else {
        state.invalidate();
        return;
    };
    if trace {
        debug!(
            "grove: leaves={} compatible={} bins={}/{} indirect={}/{} unbatched={}/{} revision={}",
            forest.leaves.len(),
            forest.compatible,
            pre.batchable_meshes.len(),
            main.batchable_meshes.len(),
            pre.multidrawable_meshes.len(),
            main.multidrawable_meshes.len(),
            pre.unbatchable_meshes.len(),
            main.unbatchable_meshes.len(),
            forest.revision
        );
    }
    let draw = functions.read().id::<bevy::pbr::DrawPrepass>();
    if !forest.compatible
        || !pre.non_mesh_items.is_empty()
        || pre
            .batchable_meshes
            .keys()
            .any(|(key, _)| key.draw_function != draw)
        || view.viewport.xy() != UVec2::ZERO
        || view.clip_from_view.w_axis.w != 1.0
        || !pre.multidrawable_meshes.is_empty()
        || !main.multidrawable_meshes.is_empty()
        || !pre.unbatchable_meshes.is_empty()
        || !main.unbatchable_meshes.is_empty()
    {
        state.invalidate();
        return;
    }
    let mut bins = vec![];
    let mut source = [None; 2];
    let [mut visible, mut forward] = [Vec::new(), Vec::new()];
    for (index, batch) in [&pre.batchable_meshes, &main.batchable_meshes]
        .into_iter()
        .enumerate()
    {
        for ((key, _), bin) in batch {
            let pipeline = key.pipeline;
            if cache.get_render_pipeline(pipeline).is_none() {
                state.invalidate();
                return;
            }
            if cache.get_render_pipeline_descriptor(pipeline).vertex.shader != LEAF_DEPTH {
                continue;
            }
            if *source[index].get_or_insert(pipeline) != pipeline {
                if trace {
                    debug!("grove: multiple pipelines in stage {index}");
                }
                state.invalidate();
                return;
            }
            let ids = if index == 0 {
                &mut visible
            } else {
                &mut forward
            };
            ids.extend(bin.entities().keys().copied());
            bins.push((
                pipeline,
                key.material_bind_group_index,
                bin.entities().len(),
            ));
        }
    }
    if trace {
        debug!("grove: instances={} / {}", visible.len(), forward.len());
    }
    let [Some(depth), Some(colour)] = source else {
        state.invalidate();
        return;
    };
    if !same_instances(&mut visible, &mut forward) || !pipes.ready(&cache, depth, colour) {
        state.invalidate();
        return;
    }
    let count = visible.len();
    let frame = Frame {
        entity,
        transform: view.world_from_view,
        clip: view.clip_from_view,
        combined: view.clip_from_world,
        viewport: view.viewport,
        revision: forest.revision,
        bins,
        visible,
    };
    if !state.repeated(frame) {
        return;
    }
    let size = view.viewport.zw();
    if state.surface.as_ref().is_none_or(|s| s.size != size) {
        state.surface = Some(Surface::new(&device, &cache, size, surface::LEAF_FORMATS));
        state.valid.store(false, Relaxed);
    }
    // Like the ground, do not retain a skipped DrawMesh during startup.
    if !state.valid.load(Relaxed) && cache.waiting_pipelines().next().is_some() {
        state.active = None;
        return;
    }
    if state.valid.load(Relaxed) {
        state.hits += 1;
    } else {
        state.misses += 1;
    }
    if state.hits + state.misses == 1 || (state.hits + state.misses).is_multiple_of(600) {
        debug!(
            "grove: trees={} reuse={} raster={}",
            count, state.hits, state.misses
        );
    }
    state.source = Some((depth, colour));
    state.active = Some(entity);
    state.depth_drawn.store(false, Relaxed);
    state.lit.store(false, Relaxed);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn equal_tree_count_does_not_make_the_depth_and_colour_sets_interchangeable() {
        let mut world = World::new();
        let [a, b, c] = std::array::from_fn(|_| MainEntity::from(world.spawn_empty().id()));
        assert!(!same_instances(&mut [], &mut []));
        assert!(!same_instances(&mut [a, b], &mut [a, c]));
        assert!(same_instances(&mut [a, b], &mut [b, a]));
        assert!(!same_instances(&mut [a, b], &mut [a]));
    }

    #[test]
    fn no_reprojection_even_for_a_subpixel_nudge_or_a_felled_tree() {
        let sample = || Frame {
            entity: Entity::PLACEHOLDER,
            transform: GlobalTransform::IDENTITY,
            clip: Mat4::IDENTITY,
            combined: None,
            viewport: UVec4::new(0, 0, 1920, 1080),
            revision: 1,
            bins: vec![],
            visible: vec![],
        };
        let mut moved = sample();
        moved.transform = GlobalTransform::from_translation(Vec3::X * 0.00001);
        let mut grove = Grove::default();
        assert!(!grove.repeated(sample()));
        assert!(grove.repeated(sample()));
        grove.active = Some(Entity::PLACEHOLDER);
        grove.valid.store(true, Relaxed);
        assert!(!grove.repeated(moved));
        assert_eq!(grove.active, None);
        assert!(!grove.valid.load(Relaxed));
        assert!(!grove.repeated(sample()));
        assert!(grove.repeated(sample()));
        assert!(
            sample()
                != Frame {
                    revision: 2,
                    ..sample()
                }
        );
        assert!(
            sample()
                != Frame {
                    viewport: UVec4::new(0, 0, 1600, 900),
                    ..sample()
                }
        );
    }
}
