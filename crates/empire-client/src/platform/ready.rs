//! Readiness crosses two threads: the WebView attaches on the Win32 STA and Bevy
//! presents the swap chain in its render app. An ECS update alone proves neither.
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};

use bevy::{
    log::tracing::{
        self, Dispatch, Event, Metadata, Subscriber, field, span, subscriber::Interest,
    },
    prelude::*,
    render::{
        Render, RenderApp, RenderSystems,
        view::{ViewTarget, window::ExtractedWindow},
    },
};

pub(super) fn install(app: &mut App) {
    let with_hud = std::env::var("EMPIRE_WEBVIEW2_HUD").as_deref() == Ok("1");
    let attached = Arc::new(AtomicBool::new(!with_hud));
    if with_hud {
        // The HUD owns its private COM controller. Observe the existing success event
        // on its owning thread, preserving Bevy's log dispatcher and filter.
        let downstream = tracing::dispatcher::get_default(Clone::clone);
        let guard = tracing::subscriber::set_default(HudAttach {
            downstream,
            attached: attached.clone(),
        });
        app.insert_non_send(AttachListener {
            guard: Some(guard),
            attached: attached.clone(),
        })
        .add_systems(PostUpdate, finish_listening);
    }
    if let Some(render) = app.get_sub_app_mut(RenderApp) {
        render.add_systems(
            Render,
            (move |windows: Query<&ExtractedWindow>,
                   views: Query<&ViewTarget>,
                   mut done: Local<bool>| {
                // render_system has submitted and presented the camera's acquired surface
                // texture. An absent or zero-sized swap chain cannot satisfy this check.
                if !*done
                    && attached.load(Ordering::Acquire)
                    && views.iter().any(ViewTarget::needs_present)
                    && windows.iter().any(|w| {
                        !w.needs_initial_present
                            && w.swap_chain_texture_view.is_some()
                            && w.swap_chain_texture.is_none()
                    })
                {
                    println!("EMPIRE_READY");
                    *done = true;
                }
            })
            .after(RenderSystems::Render),
        );
    }
}

struct AttachListener {
    guard: Option<tracing::subscriber::DefaultGuard>,
    attached: Arc<AtomicBool>,
}

fn finish_listening(mut listener: NonSendMut<AttachListener>) {
    if listener.guard.is_some() && listener.attached.load(Ordering::Acquire) {
        listener.guard.take();
    }
}

// Inspect only the startup event from the private HUD plugin. Forward existing spans,
// events and dynamic filter decisions untouched, including when RUST_LOG filters HUD info.
struct HudAttach {
    downstream: Dispatch,
    attached: Arc<AtomicBool>,
}

fn hud_info(meta: &Metadata) -> bool {
    meta.is_event()
        && meta.target() == "empire_client::hud::webview"
        && *meta.level() == tracing::Level::INFO
}

struct AttachMessage(bool);
impl field::Visit for AttachMessage {
    fn record_debug(&mut self, field: &field::Field, value: &dyn std::fmt::Debug) {
        if field.name() == "message" {
            self.0 = format!("{value:?}") == "WebView2 HUD attached by DirectComposition";
        }
    }
}

impl Subscriber for HudAttach {
    fn register_callsite(&self, meta: &'static Metadata<'static>) -> Interest {
        let interest = self.downstream.register_callsite(meta);
        if hud_info(meta) {
            Interest::always()
        } else {
            interest
        }
    }
    fn enabled(&self, meta: &Metadata) -> bool {
        hud_info(meta) || self.downstream.enabled(meta)
    }
    fn event(&self, event: &Event) {
        if hud_info(event.metadata()) {
            let mut message = AttachMessage(false);
            event.record(&mut message);
            if message.0 {
                self.attached.store(true, Ordering::Release);
            }
            if !self.downstream.enabled(event.metadata()) {
                return;
            }
        }
        self.downstream.event(event);
    }
    fn new_span(&self, data: &span::Attributes) -> span::Id {
        self.downstream.new_span(data)
    }
    fn record(&self, id: &span::Id, values: &span::Record) {
        self.downstream.record(id, values);
    }
    fn record_follows_from(&self, id: &span::Id, follows: &span::Id) {
        self.downstream.record_follows_from(id, follows);
    }
    fn enter(&self, id: &span::Id) {
        self.downstream.enter(id);
    }
    fn exit(&self, id: &span::Id) {
        self.downstream.exit(id);
    }
    fn clone_span(&self, id: &span::Id) -> span::Id {
        self.downstream.clone_span(id)
    }
    fn try_close(&self, id: span::Id) -> bool {
        self.downstream.try_close(id)
    }
}
