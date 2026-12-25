//! Depth and colour specialize independently. If only the former has
//! compiled, the mesh punches a clear-colour hole through the terrain.
use bevy::{
    core_pipeline::prepass::Opaque3dPrepass,
    pbr::{DrawPrepass, SpecializedMaterialPipelineCache},
    prelude::*,
    render::{
        RenderApp, RenderStartup,
        render_phase::{Draw, DrawError, DrawFunctions, PhaseItem, TrackedRenderPass},
        render_resource::PipelineCache,
        view::{ExtractedView, NoIndirectDrawing},
    },
};

pub(super) fn install(app: &mut App) {
    if let Some(render) = app.get_sub_app_mut(RenderApp) {
        render.add_systems(RenderStartup, wrap);
    }
}

fn wrap(world: &mut World) {
    let mut draws = world.resource::<DrawFunctions<Opaque3dPrepass>>().write();
    let index = draws.id::<DrawPrepass>().0 as usize;
    let base = draws.draw_functions.remove(index);
    draws.draw_functions.insert(
        index,
        Box::new(PairedDepth {
            base,
            compiling: false,
        }),
    );
}

struct PairedDepth {
    base: Box<dyn Draw<Opaque3dPrepass>>,
    compiling: bool,
}

impl Draw<Opaque3dPrepass> for PairedDepth {
    fn prepare(&mut self, world: &World) {
        self.base.prepare(world);
        self.compiling = world
            .resource::<PipelineCache>()
            .waiting_pipelines()
            .next()
            .is_some();
    }

    fn draw<'w>(
        &mut self,
        world: &'w World,
        pass: &mut TrackedRenderPass<'w>,
        view: Entity,
        item: &Opaque3dPrepass,
    ) -> Result<(), DrawError> {
        // Only direct mesh batches on our forward camera. Leave shadow
        // views, indirect batches and depth-only draws to Bevy. Check the
        // current view's specialization, never a previous frame's ID.
        if self.compiling
            && world.get::<NoIndirectDrawing>(view).is_some()
            && let Some(camera) = world.get::<ExtractedView>(view)
            && let Some(colour) = world
                .resource::<SpecializedMaterialPipelineCache>()
                .get(&camera.retained_view_entity)
                .and_then(|pipelines| pipelines.get(&item.main_entity()))
            && world
                .resource::<PipelineCache>()
                .get_render_pipeline(*colour)
                .is_none()
        {
            return Ok(());
        }
        self.base.draw(world, pass, view, item)
    }
}
