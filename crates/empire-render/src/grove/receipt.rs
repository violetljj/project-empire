//! A phase reporting Ok is not proof that Mesh drew anything: Bevy maps
//! RenderCommandResult::Skip and Success to the same Draw result. Count
//! instances *after* the entire command tuple (including DrawMesh) instead.
//! Only direct, single-view passes use this receipt; no GPU readback.
use bevy::{
    ecs::system::{SystemParamItem, lifetimeless::SRes},
    prelude::*,
    render::render_phase::{PhaseItem, RenderCommand, RenderCommandResult, TrackedRenderPass},
};
use std::{
    marker::PhantomData,
    sync::atomic::{AtomicUsize, Ordering::Relaxed},
};

#[derive(Resource)]
pub(crate) struct Receipt<P: PhaseItem> {
    issued: AtomicUsize,
    marker: PhantomData<fn() -> P>,
    #[cfg(debug_assertions)]
    fault: fault::Injection,
}

impl<P: PhaseItem> Default for Receipt<P> {
    fn default() -> Self {
        Self {
            issued: AtomicUsize::default(),
            marker: PhantomData,
            #[cfg(debug_assertions)]
            fault: fault::Injection::default(),
        }
    }
}

impl<P: PhaseItem> Receipt<P> {
    pub(crate) fn begin(&self, _baking: bool) {
        self.issued.store(0, Relaxed);
        #[cfg(debug_assertions)]
        self.fault.bake.store(_baking, Relaxed);
    }

    pub(crate) fn complete(&self, expected: usize) -> bool {
        let issued = self.issued.load(Relaxed);
        trace!(
            "EMPIRE_DRAW_RECEIPT phase={} issued={issued} expected={expected}",
            std::any::type_name::<P>()
        );
        expected > 0 && issued == expected
    }
}

#[cfg(not(debug_assertions))]
pub(super) type Verified<C> = (C, Submitted);
#[cfg(debug_assertions)]
pub(super) type Verified<C> = (fault::Injection, C, Submitted);

pub(super) struct Submitted;

impl<P: PhaseItem> RenderCommand<P> for Submitted {
    type Param = SRes<Receipt<P>>;
    type ViewQuery = ();
    type ItemQuery = ();

    fn render<'w>(
        item: &P,
        _: (),
        _: Option<()>,
        receipt: SystemParamItem<'w, '_, Self::Param>,
        _: &mut TrackedRenderPass<'w>,
    ) -> RenderCommandResult {
        receipt.issued.fetch_add(item.batch_range().len(), Relaxed);
        RenderCommandResult::Success
    }
}

#[cfg(debug_assertions)]
mod fault {
    use super::*;
    use bevy::render::render_resource::PipelineCache;
    use std::sync::atomic::AtomicBool;

    /// Let an actual render command return Skip once per pass type. Delay
    /// the handoff fault until all PSOs are ready to isolate the draw gate.
    pub(crate) struct Injection {
        pub bake: AtomicBool,
        cache: AtomicBool,
        present: AtomicBool,
    }

    impl Default for Injection {
        fn default() -> Self {
            let inject = std::env::var("EMPIRE_TEST_SKIP_GROUND").as_deref() == Ok("1");
            Self {
                bake: AtomicBool::default(),
                cache: AtomicBool::new(inject),
                present: AtomicBool::new(inject),
            }
        }
    }

    impl<P: PhaseItem> RenderCommand<P> for Injection {
        type Param = (SRes<Receipt<P>>, SRes<PipelineCache>);
        type ViewQuery = ();
        type ItemQuery = ();

        fn render<'w>(
            _: &P,
            _: (),
            _: Option<()>,
            (receipt, cache): SystemParamItem<'w, '_, Self::Param>,
            _: &mut TrackedRenderPass<'w>,
        ) -> RenderCommandResult {
            let fault = &receipt.fault;
            let bake = fault.bake.load(Relaxed);
            let skip = if bake {
                fault.cache.swap(false, Relaxed)
            } else {
                fault.present.load(Relaxed)
                    && cache.waiting_pipelines().next().is_none()
                    && fault.present.swap(false, Relaxed)
            };
            if skip {
                info!(
                    "EMPIRE_TEST_SKIP_GROUND phase={} bake={bake}",
                    std::any::type_name::<P>()
                );
                return RenderCommandResult::Skip;
            }
            RenderCommandResult::Success
        }
    }
}

#[test]
fn cleared_or_partially_written_surfaces_are_never_reused() {
    let receipt = Receipt::<bevy::core_pipeline::core_3d::Opaque3d>::default();
    receipt.begin(true);
    assert!(!receipt.complete(0));
    assert!(!receipt.complete(1));
    receipt.issued.store(3, Relaxed);
    assert!(!receipt.complete(4));
    assert!(receipt.complete(3));
    receipt.begin(false);
    assert!(!receipt.complete(1));
    receipt.issued.store(1, Relaxed);
    assert!(receipt.complete(1));
}
