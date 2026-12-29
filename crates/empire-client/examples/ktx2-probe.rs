//! Measure Bevy's real image loader and GPU upload without a window or scene.
#![forbid(unsafe_code)]

use std::{
    env,
    error::Error,
    io,
    path::PathBuf,
    thread,
    time::{Duration, Instant},
};

use bevy::{
    app::{PluginGroup, PluginsState},
    asset::{AssetMetaCheck, LoadState},
    image::ImageLoaderSettings,
    prelude::*,
    render::{
        RenderApp, RenderPlugin,
        pipelined_rendering::PipelinedRenderingPlugin,
        render_asset::RenderAssets,
        render_resource::{PollType, TextureFormat},
        renderer::{RenderAdapterInfo, RenderDevice},
        settings::{Backends, RenderCreation, WgpuSettings},
        texture::GpuImage,
    },
    window::{ExitCondition, WindowPlugin},
    winit::WinitPlugin,
};
use serde_json::{Value, json};

const LAYERS: [&str; 4] = [
    "terrain_grass",
    "terrain_dirt_road",
    "terrain_gravel",
    "terrain_forest_floor",
];
const MAPS: [&str; 3] = ["basecolor", "normal", "orm"];

fn main() -> Result<(), Box<dyn Error>> {
    let backend_arg = env::args().nth(1).ok_or("expected dx12 or vulkan")?;
    let backend = match backend_arg.as_str() {
        "dx12" => Backends::DX12,
        "vulkan" => Backends::VULKAN,
        _ => return Err("expected dx12 or vulkan".into()),
    };
    let format = env::args().nth(2).ok_or("expected png or ktx2")?;
    if !matches!(format.as_str(), "png" | "ktx2") {
        return Err("expected png or ktx2".into());
    }
    let asset_dir = env::args_os()
        .nth(3)
        .map_or_else(
            || PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("assets"),
            PathBuf::from,
        )
        .canonicalize()?;
    let sample_wddm = env::args().any(|arg| arg == "--sample-wddm");
    let mut app = App::new();
    empire_render::checkout_png::register(&mut app, &asset_dir.to_string_lossy());
    app.add_plugins(
        DefaultPlugins
            .build()
            .disable::<WinitPlugin>()
            .disable::<PipelinedRenderingPlugin>()
            .set(WindowPlugin {
                primary_window: None,
                exit_condition: ExitCondition::DontExit,
                ..default()
            })
            .set(AssetPlugin {
                file_path: asset_dir.to_string_lossy().into_owned(),
                meta_check: AssetMetaCheck::Never,
                ..default()
            })
            .set(RenderPlugin {
                render_creation: RenderCreation::Automatic(Box::new(WgpuSettings {
                    backends: Some(backend),
                    ..default()
                })),
                ..default()
            }),
    );
    while app.plugins_state() == PluginsState::Adding {
        thread::yield_now();
    }
    app.finish();
    app.cleanup();
    app.update();

    let adapter = app.world().resource::<RenderAdapterInfo>();
    let adapter_name = adapter.name.clone();
    let adapter_backend = format!("{:?}", adapter.backend);
    let driver_info = adapter.driver_info.clone();
    if !adapter_backend.eq_ignore_ascii_case(&backend_arg) {
        return Err(format!("requested {backend_arg}, selected {adapter_backend}").into());
    }

    let device = app.world().resource::<RenderDevice>().clone();
    wait_gpu(&device)?;
    let baseline = allocator_sample(&device);
    if sample_wddm {
        probe_signal("ready")?;
    }
    let started = Instant::now();
    let assets = app.world().resource::<AssetServer>().clone();
    let handles: Vec<Handle<Image>> = LAYERS
        .iter()
        .flat_map(|layer| {
            let format = &format;
            let assets = &assets;
            MAPS.into_iter().map(move |map| {
                let srgb = map == "basecolor";
                assets
                    .load_builder()
                    .with_settings(move |settings: &mut ImageLoaderSettings| {
                        settings.is_srgb = srgb
                    })
                    .load(format!("materials/{layer}/{map}.{format}"))
            })
        })
        .collect();

    let files: Vec<String> = LAYERS
        .iter()
        .flat_map(|layer| {
            let format = &format;
            MAPS.into_iter()
                .map(move |map| format!("materials/{layer}/{map}.{format}"))
        })
        .collect();
    let mut decoded_ms = None;
    let (payload, actual_shapes) = loop {
        app.update();
        for (index, handle) in handles.iter().enumerate() {
            if let LoadState::Failed(error) = assets.load_state(handle.id()) {
                return Err(format!("{}: {error}", files[index]).into());
            }
        }
        if decoded_ms.is_none() && handles.iter().all(|handle| assets.is_loaded(handle.id())) {
            decoded_ms = Some(elapsed_ms(started));
        }
        if let Some(result) = gpu_image_info(&app, &handles, &format)? {
            break result;
        }
        if started.elapsed() > Duration::from_secs(40) {
            return Err("timed out while waiting for texture uploads".into());
        }
        thread::sleep(Duration::from_millis(1));
    };
    wait_gpu(&device)?;
    let gpu_ready_ms = elapsed_ms(started);
    // Reclaim temporary upload buffers before reading the persistent allocations.
    for _ in 0..3 {
        app.update();
        wait_gpu(&device)?;
    }
    let after = allocator_sample(&device);
    let delta = baseline.zip(after).map(
        |((before_allocated, before_reserved), (allocated, reserved))| {
            json!({
                "allocatedBytes": i128::from(allocated) - i128::from(before_allocated),
                "reservedBytes": i128::from(reserved) - i128::from(before_reserved),
            })
        },
    );
    if sample_wddm {
        probe_signal("sample")?;
    }

    let disk_bytes = files.iter().try_fold(0, |bytes, path| {
        std::fs::metadata(asset_dir.join(path)).map(|meta| bytes + meta.len())
    })?;
    let result = json!({
        "backend": adapter_backend,
        "adapter": adapter_name,
        "driverInfo": driver_info,
        "format": format,
        "diskBytes": disk_bytes,
        "decodedMs": decoded_ms,
        "gpuReadyMs": gpu_ready_ms,
        "texturePayloadBytes": payload,
        "wgpuAllocatorDelta": delta,
        "textures": actual_shapes,
    });
    println!("KTX2_PROBE {result}");
    Ok(())
}

fn probe_signal(name: &str) -> io::Result<()> {
    use io::Write;
    println!("KTX2_PROBE_{name}");
    io::stdout().flush()?;
    io::stdin().read_line(&mut String::new())?;
    Ok(())
}

fn elapsed_ms(start: Instant) -> f64 {
    start.elapsed().as_secs_f64() * 1000.0
}

fn wait_gpu(device: &RenderDevice) -> Result<(), Box<dyn Error>> {
    device.poll(PollType::Wait {
        submission_index: None,
        timeout: Some(Duration::from_secs(20)),
    })?;
    Ok(())
}

fn allocator_sample(device: &RenderDevice) -> Option<(u64, u64)> {
    let report = device.wgpu_device().generate_allocator_report()?;
    Some((report.total_allocated_bytes, report.total_reserved_bytes))
}

type GpuImageInfo = (u64, Vec<Value>);

fn gpu_image_info(
    app: &App,
    handles: &[Handle<Image>],
    format: &str,
) -> Result<Option<GpuImageInfo>, Box<dyn Error>> {
    let assets = app
        .sub_app(RenderApp)
        .world()
        .resource::<RenderAssets<GpuImage>>();
    let images = handles
        .iter()
        .map(|handle| assets.get(handle.id()))
        .collect::<Option<Vec<_>>>();
    let Some(images) = images else {
        return Ok(None);
    };
    let mut total_bytes = 0;
    let mut shapes = Vec::new();
    for (index, image) in images.into_iter().enumerate() {
        let image = &image.texture_descriptor;
        let size = image.size;
        let srgb = index % MAPS.len() == 0;
        let expected = match (format, srgb) {
            ("ktx2", true) => TextureFormat::Bc7RgbaUnormSrgb,
            ("ktx2", false) => TextureFormat::Bc7RgbaUnorm,
            (_, true) => TextureFormat::Rgba8UnormSrgb,
            (_, false) => TextureFormat::Rgba8Unorm,
        };
        let expected_levels = if format == "ktx2" {
            size.width.max(size.height).ilog2() + 1
        } else {
            1
        };
        if image.format != expected || image.mip_level_count != expected_levels {
            return Err(format!(
                "texture {index}: expected {expected:?} / {expected_levels}, found {image:?}"
            )
            .into());
        }
        let (block_w, block_h) = image.format.block_dimensions();
        let block_bytes = image
            .format
            .block_copy_size(None)
            .ok_or("unsupported GPU format")?;
        for level in 0..image.mip_level_count {
            let width = (size.width >> level).max(1).div_ceil(block_w);
            let height = (size.height >> level).max(1).div_ceil(block_h);
            total_bytes += u64::from(width * height * block_bytes);
        }
        shapes.push(json!({
            "size": [size.width, size.height],
            "mipLevels": image.mip_level_count,
            "format": format!("{:?}", image.format),
        }));
    }
    Ok(Some((total_bytes, shapes)))
}
