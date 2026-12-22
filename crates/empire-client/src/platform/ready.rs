//! Readiness crosses two threads: the WebView attaches on the Win32 STA and Bevy
//! presents the swap chain in its render app. An ECS update alone proves neither.
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};
use std::time::{Duration, Instant};

use bevy::{
    camera::NormalizedRenderTarget,
    log::tracing::{
        self, Dispatch, Event, Metadata, Subscriber, field, span, subscriber::Interest,
    },
    prelude::*,
    render::{
        Render, RenderApp, RenderSystems,
        camera::ExtractedCamera,
        sync_world::MainEntity,
        view::{ViewTarget, window::ExtractedWindow},
    },
    window::{PrimaryWindow, RawHandleWrapper},
};

pub(super) fn install(app: &mut App, probe: bool) {
    let with_hud = empire_client_core::webview_hud_enabled();
    if probe {
        info!("EMPIRE_STARTUP phase=platform_probe_install");
        if with_hud {
            // The HUD requests its environment in the first PreUpdate with a native window.
            // These surrounding schedules bound the call without changing the HUD's ordering.
            app.add_systems(
                First,
                (|window: Query<&RawHandleWrapper, With<PrimaryWindow>>| {
                    info!(
                        "EMPIRE_STARTUP phase=before_first_preupdate raw_primary={}",
                        window.single().is_ok()
                    );
                })
                .run_if(run_once),
            )
            .add_systems(
                Update,
                (|| info!("EMPIRE_STARTUP phase=after_first_preupdate")).run_if(run_once),
            );
        }
    }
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
        if probe {
            let detailed = std::env::var("EMPIRE_FRAME_US").as_deref() == Ok("1");
            render
                .insert_resource(PresentSample {
                    intervals: detailed.then(|| Vec::with_capacity(512)),
                    ..default()
                })
                .add_systems(
                    Render,
                    (
                        record_acquisition
                            .after(RenderSystems::PrepareViews)
                            .before(RenderSystems::Render),
                        measure_presents.after(RenderSystems::Render),
                    ),
                );
        }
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
                    if probe {
                        info!("EMPIRE_STARTUP phase=ready");
                    }
                    println!("EMPIRE_READY");
                    *done = true;
                }
            })
            .after(RenderSystems::Render),
        );
    }
}

#[derive(Resource, Default)]
struct PresentSample {
    target: Option<(Entity, UVec2)>,
    acquired: bool,
    started: Option<Instant>,
    frames: u64,
    // Debug probe only: exact post-present intervals. An FPS average cannot
    // reconstruct the p99 of a stampede, a pan into fog or a barrage.
    intervals: Option<Vec<u64>>,
    previous: Option<Instant>,
}

fn record_acquisition(
    primary: Query<(Entity, &ExtractedWindow), With<PrimaryWindow>>,
    mut sample: ResMut<PresentSample>,
) {
    // Resize drops the previous texture in PrepareViews. Only accept a surface
    // actually acquired for this render pass after that reconfiguration.
    let window = primary.single().ok();
    let target =
        window.map(|(entity, w)| (entity, UVec2::new(w.physical_width, w.physical_height)));
    if sample.target != target {
        sample.target = target;
        sample.started = None;
        sample.previous = None;
        if let Some(intervals) = &mut sample.intervals {
            intervals.clear();
        }
        sample.frames = 0;
    }
    sample.acquired = window.is_some_and(|(_, w)| w.swap_chain_texture.is_some());
}

fn measure_presents(
    primary: Query<(Entity, MainEntity, &ExtractedWindow), With<PrimaryWindow>>,
    views: Query<(&ViewTarget, &ExtractedCamera)>,
    mut sample: ResMut<PresentSample>,
) {
    let Ok((entity, main, window)) = primary.single() else {
        return;
    };
    let size = UVec2::new(window.physical_width, window.physical_height);
    if !sample.acquired
        || sample.target != Some((entity, size))
        || window.swap_chain_texture.is_some()
    {
        return;
    }
    // Mirror Bevy's camera-to-window predicate. render_system's present() takes
    // the acquired texture; this excludes empty initial commits and offscreen views.
    if !views.iter().any(|(view, camera)| {
        matches!(camera.target, Some(NormalizedRenderTarget::Window(w)) if w.entity() == main)
            && view.needs_present()
    }) {
        return;
    }
    let now = Instant::now();
    if let Some(previous) = sample.previous.replace(now)
        && let Some(intervals) = &mut sample.intervals
    {
        intervals.push(now.duration_since(previous).as_micros() as u64);
    }
    let Some(started) = sample.started else {
        // Emit once per primary surface size. The first event timestamps the same
        // post-present observation that starts the first FPS interval.
        info!(
            "EMPIRE_STARTUP phase=first_present width={} height={}",
            size.x, size.y
        );
        sample.started = Some(now);
        return;
    };
    sample.frames += 1;
    let elapsed = now.duration_since(started);
    if elapsed >= Duration::from_secs(1) {
        // Wall time aligns this batch to probe input only. Clock adjustments
        // cannot affect the measured intervals, all taken with Instant.
        if let Some(intervals) = &mut sample.intervals {
            let end = std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap_or_default()
                .as_micros();
            // Format before entering the line writer. Formatting the Vec
            // directly flushes partial 1 KiB chunks at high frame rates;
            // a simultaneous tracing line on stderr can splice the JSON.
            use std::io::Write;
            let line = format!("EMPIRE_FRAME_US end_unix_us={end} intervals={intervals:?}\n");
            if let Err(error) = std::io::stdout().write_all(line.as_bytes()) {
                warn_once!("Could not write frame timings: {error}");
            }
            intervals.clear();
        }
        let seconds = elapsed.as_secs_f64();
        println!(
            "EMPIRE_FRAME_SAMPLE source=primary_swapchain_present width={} height={} frames={} elapsed_ms={:.3} fps={:.3}",
            size.x,
            size.y,
            sample.frames,
            seconds * 1000.0,
            sample.frames as f64 / seconds
        );
        sample.started = Some(now);
        sample.frames = 0;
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
