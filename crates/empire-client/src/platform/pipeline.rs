//! Keep the frame pipeline parallel, not every link in the chain.
//!
//! Waking four workers to dispatch each group of tiny systems was more
//! expensive than running the systems on the owning thread. This changes
//! neither the pipelined render sub-app nor the game's simulation thread.
//! Explicit parallel jobs (asset decode, shader compile, terrain carving,
//! mesh/transform queries) still have their pools.
use bevy::{
    core_pipeline::Core3d,
    ecs::schedule::SingleThreadedExecutor,
    prelude::*,
    render::{
        ExtractSchedule, Render, RenderApp, RenderPlugin, RenderSystems,
        mesh::allocator::MeshAllocatorSettings,
        settings::{MemoryHints, RenderCreation},
    },
};

mod alignment;

pub(crate) fn renderer() -> RenderPlugin {
    let mut plugin = RenderPlugin::default();
    if let RenderCreation::Automatic(settings) = &mut plugin.render_creation {
        // Avoid reserving giant blocks for the last few atlas pages of
        // a unit. Keep all texture formats, extents and mip chains.
        settings.memory_hints = MemoryHints::MemoryUsage;
    }
    plugin
}

fn local(schedule: &mut Schedule) {
    schedule.set_executor(SingleThreadedExecutor::new());
}

pub(super) fn install(app: &mut App) {
    app.edit_schedule(First, local)
        .edit_schedule(PreUpdate, local)
        .edit_schedule(Update, local)
        .edit_schedule(PostUpdate, local)
        .edit_schedule(Last, local)
        .edit_schedule(bevy::app::SpawnScene, local)
        .edit_schedule(FixedFirst, local)
        .edit_schedule(FixedPreUpdate, local)
        .edit_schedule(FixedUpdate, local)
        .edit_schedule(FixedPostUpdate, local)
        .edit_schedule(FixedLast, local);
    if let Some(render) = app.get_sub_app_mut(RenderApp) {
        if let Some(update) = render.update_schedule {
            render.edit_schedule(update, local);
        }
        render
            .edit_schedule(First, local)
            .edit_schedule(bevy::render::renderer::RenderGraph, local)
            .edit_schedule(bevy::core_pipeline::Core2d, local)
            .edit_schedule(Render, local)
            .edit_schedule(ExtractSchedule, |schedule| {
                local(schedule);
                // The executor owns this setting. Restore Bevy's handoff:
                // extract records commands while the main world is lent
                // out, then the render thread applies them AFTER the swap.
                schedule.set_apply_final_deferred(false);
            })
            .edit_schedule(Core3d, local);

        // The battlefield has many layouts and strongly skewed mesh sizes.
        // A growing 512 MiB slab can pin hundreds of MiB of empty space
        // and must coexist with its replacement during a resize. These
        // are allocator block sizes, NOT restrictions on an artist's mesh.
        render.add_systems(
            Render,
            alignment::prepare
                .after(RenderSystems::ExtractCommands)
                .before(RenderSystems::PrepareAssets),
        );
        let mut settings = render.world_mut().resource_mut::<MeshAllocatorSettings>();
        settings.max_slab_size = 32 << 20;
        // Bevy reserves a whole offset table per general slab, including
        // partially filled ones. Large static batches need no suballocator.
        settings.large_threshold = 1 << 20;
    }
}
