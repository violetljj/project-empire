//! Measurement for the TASK-218 risk checks: frame-time distribution, the GPU and backend in use, and
//! whether Bevy's GPU preprocessing and culling are active on it (the DX12 question).
use bevy::diagnostic::DiagnosticsStore;
use bevy::prelude::*;
use bevy::render::diagnostic::RenderDiagnosticsPlugin;
use bevy::render::batching::gpu_preprocessing::{GpuPreprocessingMode, GpuPreprocessingSupport};
use bevy::render::renderer::{RenderAdapterInfo, RenderDevice};
use bevy::render::view::window::screenshot::{save_to_disk, Screenshot};
use bevy::render::{Render, RenderApp, RenderSystems};

/// Seconds of frames per report.
const WINDOW: f32 = 5.0;

pub struct DiagnosticsPlugin;

impl Plugin for DiagnosticsPlugin {
    fn build(&self, app: &mut App) {
        app.add_systems(Update, (frame_report, unattended_run, shot_on_request));
        // `EMPIRE_GPU_PASSES=1` times every render pass on the GPU (timestamp queries; DX12 and Vulkan).
        if std::env::var_os("EMPIRE_GPU_PASSES").is_some() {
            app.add_plugins(RenderDiagnosticsPlugin).add_systems(Update, gpu_pass_report);
            app.add_systems(Last, asset_churn_report);
            // Where a frame's time goes on the CPU: the main world (simulation hand-off, input, ECS
            // systems) and the render world (extracted data, batching, command encoding and submit).
            app.init_resource::<Stopwatch>()
                .add_systems(First, start_watch)
                .add_systems(Last, stop_watch("main"));
            if let Some(render_app) = app.get_sub_app_mut(RenderApp) {
                render_app.init_resource::<Stopwatch>().init_resource::<Phases>().add_systems(
                    Render,
                    (start_watch.in_set(RenderSystems::ExtractCommands), stop_watch("render").in_set(RenderSystems::PostCleanup)),
                );
                probes::install(render_app);
                // The render world by stage: each mark closes the stage before it.
                for (i, set) in PHASES.iter().enumerate() {
                    if set.1 == RenderSystems::Render {
                        render_app.add_systems(Render, phase_mark(i).in_set(RenderSystems::Render).before(bevy::render::renderer::render_system));
                    } else {
                        render_app.add_systems(Render, phase_mark(i).in_set(set.1.clone()));
                    }
                }
            }
        }
        if let Some(render_app) = app.get_sub_app_mut(RenderApp) {
            render_app.add_systems(Render, gpu_report);
        }
    }
}

fn frame_report(time: Res<Time>, mut frames: Local<Vec<f32>>, mut elapsed: Local<f32>, mut skipped_warmup: Local<bool>) {
    let dt = time.delta_secs();
    *elapsed += dt;
    frames.push(dt * 1000.0);
    if *elapsed < WINDOW {
        return;
    }
    // The first window includes shader compilation and asset loading.
    if *skipped_warmup {
        let mut sorted = frames.clone();
        sorted.sort_by(f32::total_cmp);
        let pick = |q: f32| sorted[((sorted.len() - 1) as f32 * q) as usize];
        let mean = sorted.iter().sum::<f32>() / sorted.len() as f32;
        info!(target: "empire_client::render::diagnostics",
            "frames: {} · {:.0} fps · mean {mean:.2} ms · p50 {:.2} · p99 {:.2} · max {:.2} · units {}",
            sorted.len(), sorted.len() as f32 / *elapsed, pick(0.5), pick(0.99), pick(1.0), super::lab::lab_unit_count()
        );
    }
    *skipped_warmup = true;
    frames.clear();
    *elapsed = 0.0;
}

/// `EMPIRE_LAB_SECONDS=n` runs unattended: a screenshot one second before the end (to
/// `EMPIRE_LAB_SHOT`, default `lab.png`), then exit. Used for the recorded risk checks.
fn unattended_run(mut commands: Commands, time: Res<Time>, mut shot_taken: Local<bool>, mut exit: MessageWriter<AppExit>) {
    let Some(limit) = std::env::var("EMPIRE_LAB_SECONDS").ok().and_then(|v| v.parse::<f32>().ok()) else { return };
    let now = time.elapsed_secs();
    if !*shot_taken && now >= limit - 1.0 {
        *shot_taken = true;
        let path = std::env::var("EMPIRE_LAB_SHOT").unwrap_or_else(|_| "lab.png".into());
        commands.spawn(Screenshot::primary_window()).observe(save_to_disk(path));
    }
    if now >= limit {
        exit.write(AppExit::Success);
    }
}

/// `EMPIRE_SHOT_REQUEST=<file>` keeps a dev session open for look-dev: whenever that file appears it is
/// read as `<png path>[|<x>,<z>[|<zoom>]]`, the camera moves there if asked, a screenshot is taken next
/// frame and the request file is deleted. With `embedded_watcher` shader edits reload live, so a shader
/// tweak costs a file copy and a screenshot instead of a rebuild.
fn shot_on_request(
    mut commands: Commands,
    time: Res<Time>,
    mut next_check: Local<f32>,
    mut pending: Local<Option<String>>,
    mut cameras: Query<(&mut Transform, &mut Projection), With<Camera3d>>,
) {
    if let Some(path) = pending.take() {
        commands.spawn(Screenshot::primary_window()).observe(save_to_disk(path));
        return;
    }
    let Ok(request) = std::env::var("EMPIRE_SHOT_REQUEST") else { return };
    if time.elapsed_secs() < *next_check {
        return;
    }
    *next_check = time.elapsed_secs() + 0.25;
    let Ok(text) = std::fs::read_to_string(&request) else { return };
    let _ = std::fs::remove_file(&request);
    let mut parts = text.trim().split('|');
    let Some(path) = parts.next().filter(|p| !p.is_empty()) else { return };
    let focus = parts.next().and_then(|f| {
        let (x, z) = f.split_once(',')?;
        Some(Vec3::new(x.trim().parse().ok()?, 0.0, z.trim().parse().ok()?))
    });
    let zoom = parts.next().and_then(|z| z.trim().parse::<f32>().ok());
    for (mut transform, mut projection) in &mut cameras {
        if let Some(target) = focus {
            *transform = Transform::from_translation(target + super::look::CAMERA_OFFSET).looking_at(target, Vec3::Y);
        }
        if let (Some(zoom), Projection::Orthographic(ortho)) = (zoom, projection.as_mut()) {
            ortho.scaling_mode = bevy::camera::ScalingMode::FixedVertical { viewport_height: zoom };
        }
    }
    // Give the moved camera (and TAA) a frame before capturing.
    *pending = Some(path.to_owned());
}

/// CPU milliseconds spent between two points of one world's schedule, reported every two seconds.
#[derive(Resource, Default)]
struct Stopwatch {
    started: Option<std::time::Instant>,
    spans: Vec<f32>,
    since: Option<std::time::Instant>,
}

fn start_watch(mut watch: ResMut<Stopwatch>) {
    watch.started = Some(std::time::Instant::now());
}

fn stop_watch(world: &'static str) -> impl FnMut(ResMut<Stopwatch>) {
    move |mut watch| lap(world, &mut watch)
}

// Keep the individual tails as well as the two-second averages. These
// are wall times between markers (including waits), not summed thread CPU.
// The window probe timestamps presentation on the same clock.
fn slow_span(marker: &str, ms: f32) {
    if ms >= 12.0 {
        debug!(target: "empire_client::render::spikes",
            "EMPIRE_CPU_SPAN marker={marker} ms={ms:.3} end_unix_us={}",
            std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)
                .unwrap_or_default().as_micros());
    }
}

fn lap(world: &str, watch: &mut Stopwatch) {
    let now = std::time::Instant::now();
    let Some(started) = watch.started.take() else { return };
    let ms = (now - started).as_secs_f32() * 1000.0;
    slow_span(world, ms);
    watch.spans.push(ms);
    let since = *watch.since.get_or_insert(now);
    if (now - since).as_secs_f32() < 2.0 {
        return;
    }
    let mut spans = std::mem::take(&mut watch.spans);
    watch.since = Some(now);
    spans.sort_by(f32::total_cmp);
    let mean = spans.iter().sum::<f32>() / spans.len() as f32;
    let p95 = spans[(spans.len() - 1) * 95 / 100];
    info!(target: "empire_client::render::diagnostics", "EMPIRE_CPU_SPLIT world={world} frames={} mean_ms={mean:.2} p95_ms={p95:.2}", spans.len());
}

/// Assets changed per frame by kind, every two seconds: a material or image modified each frame is
/// prepared again and dirties its whole bind-group slab.
/// A mesh tag also carries slopes on trees and the clock on cloth. Count the actual VAT material.
type DrawnMesh = (Has<MeshMaterial3d<super::vat::VatMaterial>>, Has<bevy::light::NotShadowCaster>, &'static ViewVisibility);

#[allow(clippy::too_many_arguments)] // one reader per asset kind
fn asset_churn_report(
    mut standard: MessageReader<AssetEvent<StandardMaterial>>,
    mut fogged: MessageReader<AssetEvent<super::fog_material::FoggedMaterial>>,
    mut vat: MessageReader<AssetEvent<super::vat::VatMaterial>>,
    mut terrain: MessageReader<AssetEvent<super::terrain::TerrainMaterial>>,
    mut images: MessageReader<AssetEvent<Image>>,
    mut meshes: MessageReader<AssetEvent<Mesh>>,
    drawn: Query<DrawnMesh, With<Mesh3d>>,
    time: Res<Time<Real>>,
    mut sums: Local<([u32; 6], [u32; 6], u32, f32)>,
) {
    fn count<T: Asset>(r: &mut MessageReader<AssetEvent<T>>) -> (u32, u32) {
        r.read().fold((0, 0), |(m, a), e| match e {
            AssetEvent::Modified { .. } => (m + 1, a),
            AssetEvent::Added { .. } => (m, a + 1),
            _ => (m, a),
        })
    }
    let all = [count(&mut standard), count(&mut fogged), count(&mut vat), count(&mut terrain), count(&mut images), count(&mut meshes)];
    for (i, (m, a)) in all.into_iter().enumerate() {
        sums.0[i] += m;
        sums.1[i] += a;
    }
    sums.2 += 1;
    sums.3 += time.delta_secs();
    if sums.3 < 2.0 {
        return;
    }
    let names = ["standard", "fogged", "vat", "terrain", "image", "mesh"];
    let frames = sums.2.max(1) as f32;
    let list: Vec<String> = names.iter().enumerate().map(|(i, n)| format!("{n}={:.1}/{:.1}", sums.0[i] as f32 / frames, sums.1[i] as f32 / frames)).collect();
    let (mut all, mut vat, mut shadowless, mut visible) = (0, 0, 0, 0);
    for (tagged, no_shadow, seen) in &drawn {
        all += 1;
        vat += usize::from(tagged);
        shadowless += usize::from(no_shadow);
        visible += usize::from(seen.get());
    }
    info!(target: "empire_client::render::diagnostics", "EMPIRE_ASSET_CHURN meshes={all} vat={vat} no_shadow={shadowless} visible={visible} modified/added per frame {}", list.join(" "));
    *sums = default();
}

/// Render stages in schedule order, by the set whose start closes the stage before. `prepare_assets`
/// runs on through mesh preparation and specialisation; `prepare_views` includes acquiring the
/// swap-chain image, so on a GPU-bound frame it is mostly waiting for the GPU, not CPU work.
/// `prepare` is split into its sub-sets; `render` is marked before `render_system` (graph encode and submit).
const PHASES: [(&str, RenderSystems); 14] = [
    ("extract_commands", RenderSystems::ExtractCommands),
    ("prepare_assets", RenderSystems::PrepareAssets),
    ("prepare_views_acquire", RenderSystems::PrepareViews),
    ("queue", RenderSystems::Queue),
    ("phase_sort", RenderSystems::PhaseSort),
    ("prepare_resources", RenderSystems::PrepareResources),
    ("batch_phases", RenderSystems::PrepareResourcesBatchPhases),
    ("write_phase_buffers", RenderSystems::PrepareResourcesWritePhaseBuffers),
    ("collect_phase_buffers", RenderSystems::PrepareResourcesCollectPhaseBuffers),
    ("flush", RenderSystems::PrepareResourcesFlush),
    ("bind_groups", RenderSystems::PrepareBindGroups),
    ("render", RenderSystems::Render),
    ("cleanup", RenderSystems::Cleanup),
    ("post_cleanup", RenderSystems::PostCleanup),
];

#[derive(Resource, Default)]
struct Phases {
    last: Option<(usize, std::time::Instant)>,
    sums: [f32; PHASES.len()],
    frames: u32,
    since: Option<std::time::Instant>,
}

fn phase_mark(i: usize) -> impl FnMut(ResMut<Phases>) {
    move |mut phases| {
        let now = std::time::Instant::now();
        if let Some((j, at)) = phases.last
            && j < i
        {
            let ms = (now - at).as_secs_f32() * 1000.0;
            slow_span(PHASES[j].0, ms);
            phases.sums[j] += ms;
        }
        phases.last = Some((i, now));
        if i + 1 < PHASES.len() {
            return;
        }
        phases.frames += 1;
        let since = *phases.since.get_or_insert(now);
        if (now - since).as_secs_f32() < 2.0 {
            return;
        }
        let frames = phases.frames.max(1) as f32;
        let list: Vec<String> = PHASES[..PHASES.len() - 1].iter().zip(phases.sums).map(|((name, _), ms)| format!("{name}={:.2}", ms / frames)).collect();
        info!(target: "empire_client::render::diagnostics", "EMPIRE_RENDER_PHASES {}", list.join(" "));
        *phases = Phases { since: Some(now), ..default() };
    }
}

/// Every two seconds, the GPU milliseconds of each render pass that costs at least 0.05 ms, dearest first.
fn gpu_pass_report(store: Res<DiagnosticsStore>, time: Res<Time>, mut next: Local<f32>) {
    let now = time.elapsed_secs();
    if now < *next {
        return;
    }
    *next = now + 2.0;
    let mut passes: Vec<(String, f64)> = store
        .iter()
        .filter_map(|d| {
            let name = d.path().as_str().strip_suffix("/elapsed_gpu")?;
            Some((name.trim_start_matches("render/").to_owned(), d.average()?))
        })
        .filter(|(_, ms)| *ms >= 0.05)
        .collect();
    if passes.is_empty() {
        return;
    }
    passes.sort_by(|a, b| b.1.total_cmp(&a.1));
    let list: Vec<String> = passes.iter().map(|(name, ms)| format!("{name}={ms:.2}")).collect();
    info!(target: "empire_client::render::diagnostics", "EMPIRE_GPU_PASSES {}", list.join(" "));
    pipeline_counts(&store);
    let mut cpu: Vec<(String, f64)> = store
        .iter()
        .filter_map(|d| Some((d.path().as_str().strip_suffix("/elapsed_cpu")?.trim_start_matches("render/").to_owned(), d.average()?)))
        .filter(|(_, ms)| *ms >= 0.05)
        .collect();
    cpu.sort_by(|a, b| b.1.total_cmp(&a.1));
    let list: Vec<String> = cpu.iter().map(|(name, ms)| format!("{name}={ms:.2}")).collect();
    info!(target: "empire_client::render::diagnostics", "EMPIRE_CPU_PASSES {}", list.join(" "));
}

/// Bevy stamps each GPU readback once. Show one actual readback alongside
/// the rolling pass times. Never combine a previous scene's counters with
/// a new one; a missing query (e.g. a timestamp-only span) is not zero work.
fn pipeline_counts(store: &DiagnosticsStore) {
    let Some(latest) = store.iter()
        .filter(|d| d.path().as_str().ends_with("/elapsed_gpu"))
        .filter_map(|d| Some(d.measurement()?.time))
        .max()
    else { return };
    let mut counts = std::collections::BTreeMap::new();
    for d in store.iter() {
        let Some((pass, counter)) = d.path().as_str().rsplit_once('/') else { continue };
        let key = match counter {
            "vertex_shader_invocations" => "vs",
            "fragment_shader_invocations" => "fs",
            "clipper_invocations" => "clip",
            "clipper_primitives_out" => "out",
            "compute_shader_invocations" => "cs",
            _ => continue,
        };
        if d.measurement().is_some_and(|m| m.time == latest) {
            let value: u64 = d.measurements()
                .filter(|m| m.time == latest)
                .map(|m| m.value as u64)
                .sum();
            counts.entry(pass.trim_start_matches("render/"))
                .or_insert_with(std::collections::BTreeMap::new)
                .insert(key, value);
        }
    }
    if !counts.is_empty()
        && let Ok(json) = serde_json::to_string(&counts)
    {
        info!(target: "empire_client::render::diagnostics", "EMPIRE_GPU_WORK {json}");
    }
}

fn gpu_report(
    adapter: Option<Res<RenderAdapterInfo>>,
    device: Option<Res<RenderDevice>>,
    preprocessing: Option<Res<GpuPreprocessingSupport>>,
    mut done: Local<bool>,
) {
    if *done {
        return;
    }
    let (Some(adapter), Some(device), Some(preprocessing)) = (adapter, device, preprocessing) else { return };
    *done = true;
    let features = device.features();
    let mode = match preprocessing.max_supported_mode {
        GpuPreprocessingMode::None => "none",
        GpuPreprocessingMode::PreprocessingOnly => "preprocessing only",
        GpuPreprocessingMode::Culling => "preprocessing + culling",
    };
    info!(target: "empire_client::render::diagnostics",
        "gpu: {} · backend {:?} · driver {} {}",
        adapter.name, adapter.backend, adapter.driver, adapter.driver_info
    );
    info!(target: "empire_client::render::diagnostics",
        "gpu preprocessing: {mode} · culling {} · indirect-first-instance {} · multi-draw-indirect-count {}",
        preprocessing.is_culling_supported(),
        features.contains(bevy::render::render_resource::WgpuFeatures::INDIRECT_FIRST_INSTANCE),
        features.contains(bevy::render::render_resource::WgpuFeatures::MULTI_DRAW_INDIRECT_COUNT),
    );
}

/// When each suspect of the bind-group stage finishes, in ms after the stage opens (the stage's
/// systems run in parallel, so the latest finisher is the one holding the frame).
mod probes {
    use std::time::Instant;

    use bevy::prelude::*;
    use bevy::render::{Render, RenderSystems};

    #[derive(Resource, Default)]
    struct Probes {
        start: Option<Instant>,
        sums: Vec<(&'static str, f32)>,
        frames: u32,
        since: Option<Instant>,
    }

    fn open(mut p: ResMut<Probes>, allocator: Res<bevy::render::mesh::allocator::MeshAllocator>) {
        let now = Instant::now();
        p.start = Some(now);
        p.frames += 1;
        let since = *p.since.get_or_insert(now);
        if (now - since).as_secs_f32() >= 2.0 {
            let frames = p.frames.max(1) as f32;
            let list: Vec<String> = p.sums.iter().map(|(n, ms)| format!("{n}={:.2}", ms / frames)).collect();
            info!(target: "empire_client::render::diagnostics", "EMPIRE_BIND_PROBES metadata_slabs={} morph_slabs={} {}", allocator.metadata_slabs().count(), allocator.morph_target_slabs().count(), list.join(" "));
            *p = Probes { start: Some(now), since: Some(now), ..default() };
        }
    }

    fn done(name: &'static str) -> impl FnMut(ResMut<Probes>) {
        move |mut p| {
            let Some(start) = p.start else { return };
            let ms = start.elapsed().as_secs_f32() * 1000.0;
            match p.sums.iter_mut().find(|(n, _)| *n == name) {
                Some((_, sum)) => *sum += ms,
                None => p.sums.push((name, ms)),
            }
        }
    }

    pub(super) fn install(app: &mut SubApp) {
        use bevy::pbr::{prepare_mesh_bind_groups, prepare_mesh_view_bind_groups, prepare_prepass_view_bind_group};
        use bevy::render::material_bind_groups::{prepare_material_bind_groups, write_material_bind_group_buffers};
        let set = RenderSystems::PrepareBindGroups;
        app.init_resource::<Probes>().add_systems(
            Render,
            (
                open.after(RenderSystems::PrepareResourcesFlush).before(set.clone()),
                done("mesh").after(prepare_mesh_bind_groups).in_set(set.clone()),
                done("mesh_view").after(prepare_mesh_view_bind_groups).in_set(set.clone()),
                done("prepass_view").after(prepare_prepass_view_bind_group).in_set(set.clone()),
                done("material").after(prepare_material_bind_groups).in_set(set.clone()),
                done("material_write").after(write_material_bind_group_buffers).in_set(set.clone()),
                done("all_bind_groups").after(set.clone()).before(RenderSystems::Render),
                done("pipelines").in_set(RenderSystems::Render).before(bevy::render::renderer::render_system),
                done("submitted").after(bevy::render::renderer::render_system).in_set(RenderSystems::Render),
            ),
        );
    }
}
