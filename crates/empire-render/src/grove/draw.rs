use super::{
    AlphaMask3d, AlphaMask3dPrepass, ExtractedView, Grove, Pipelines, Relaxed,
    ViewBinnedRenderPhases, receipt::Verified,
};
use bevy::{
    pbr::{
        DrawMaterial, DrawPrepass, SetMaterialBindGroup, SetMeshViewBindGroup,
        SetMeshViewBindingArrayBindGroup,
    },
    prelude::*,
    render::{
        render_phase::{Draw, DrawError, DrawFunctions, RenderCommandState, TrackedRenderPass},
        render_resource::*,
        renderer::{RenderContext, ViewQuery},
    },
};

// Decorate only Bevy's PBR draws, preserving their IDs, ordering, mesh
// batching, material slots and all other alpha-test renderers.
pub(super) fn install(world: &mut World) {
    let views = RenderCommandState::new(world);
    let mut funcs = world.resource::<DrawFunctions<AlphaMask3d>>().write();
    let i = funcs.id::<DrawMaterial>().0 as usize;
    let base = funcs.draw_functions.remove(i);
    funcs
        .draw_functions
        .insert(i, Box::new(Colour { base, views }));
    drop(funcs);
    let bake = RenderCommandState::new(world);
    let mut funcs = world
        .resource::<DrawFunctions<AlphaMask3dPrepass>>()
        .write();
    let i = funcs.id::<DrawPrepass>().0 as usize;
    let base = funcs.draw_functions.remove(i);
    funcs.draw_functions.insert(i, Box::new(Depth(base, bake)));
}

pub(super) fn capture(
    world: &World,
    view: ViewQuery<&'static ExtractedView>,
    grove: Res<Grove>,
    phases: Res<ViewBinnedRenderPhases<AlphaMask3dPrepass>>,
    mut ctx: RenderContext,
) {
    let entity = view.entity();
    if grove.active != Some(entity) || grove.valid.load(Relaxed) {
        return;
    }
    let Some(phase) = phases.get(&view.into_inner().retained_view_entity) else {
        return;
    };
    let Some(s) = &grove.surface else {
        return;
    };
    let expected = grove.frame.as_ref().map_or(0, |frame| frame.visible.len());
    grove.valid.store(
        s.raster(world, &mut ctx, phase, entity, &grove.baking, expected),
        Relaxed,
    );
}

struct Depth(
    Box<dyn Draw<AlphaMask3dPrepass>>,
    RenderCommandState<AlphaMask3dPrepass, Verified<DrawPrepass>>,
);

impl Draw<AlphaMask3dPrepass> for Depth {
    fn prepare(&mut self, world: &World) {
        self.0.prepare(world);
        if world.resource::<Grove>().baking.load(Relaxed) {
            self.1.prepare(world);
        }
    }
    fn draw<'w>(
        &mut self,
        world: &'w World,
        pass: &mut TrackedRenderPass<'w>,
        view: Entity,
        item: &AlphaMask3dPrepass,
    ) -> Result<(), DrawError> {
        let g = world.resource::<Grove>();
        let id = item.batch_set_key.pipeline;
        let matches = g.active == Some(view) && g.source.is_some_and(|p| p.0 == id);
        if g.baking.load(Relaxed) {
            if !matches {
                return Ok(());
            }
            let mut key = item.batch_set_key.clone();
            key.pipeline = world.resource::<Pipelines>().bake[&id];
            let baked = AlphaMask3dPrepass {
                batch_set_key: key,
                bin_key: item.bin_key.clone(),
                representative_entity: item.representative_entity,
                batch_range: item.batch_range.clone(),
                extra_index: item.extra_index.clone(),
            };
            return self.1.draw(world, pass, view, &baked);
        }
        if !matches || !g.valid.load(Relaxed) {
            return self.0.draw(world, pass, view, item);
        }
        if !g.depth_drawn.swap(true, Relaxed) {
            let pipeline = world.resource::<Pipelines>().cover[&id];
            let cache = world.resource::<PipelineCache>();
            pass.set_render_pipeline(
                cache
                    .get_render_pipeline(pipeline)
                    .expect("prepared coverage"),
            );
            pass.set_bind_group(0, &g.surface.as_ref().expect("active surface").group, &[]);
            pass.draw(0..3, 0..1);
        }
        Ok(())
    }
}

type ViewGroups = (
    SetMeshViewBindGroup<0>,
    SetMeshViewBindingArrayBindGroup<1>,
    SetMaterialBindGroup<3>,
);
struct Colour {
    base: Box<dyn Draw<AlphaMask3d>>,
    views: RenderCommandState<AlphaMask3d, ViewGroups>,
}

impl Draw<AlphaMask3d> for Colour {
    fn prepare(&mut self, world: &World) {
        self.base.prepare(world);
        self.views.prepare(world);
    }
    fn draw<'w>(
        &mut self,
        world: &'w World,
        pass: &mut TrackedRenderPass<'w>,
        view: Entity,
        item: &AlphaMask3d,
    ) -> Result<(), DrawError> {
        let g = world.resource::<Grove>();
        let id = item.batch_set_key.pipeline;
        if g.active != Some(view)
            || g.source.is_none_or(|p| p.1 != id)
            || !g.depth_drawn.load(Relaxed)
        {
            return self.base.draw(world, pass, view, item);
        }
        if !g.lit.swap(true, Relaxed) {
            let pipeline = world.resource::<Pipelines>().light[&id];
            let cache = world.resource::<PipelineCache>();
            pass.set_render_pipeline(
                cache
                    .get_render_pipeline(pipeline)
                    .expect("prepared lighting"),
            );
            self.views.draw(world, pass, view, item)?;
            pass.set_bind_group(2, &g.surface.as_ref().expect("active surface").group, &[]);
            pass.draw(0..3, 0..1);
        }
        Ok(())
    }
}
