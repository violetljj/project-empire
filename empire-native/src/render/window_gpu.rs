use std::sync::Arc;
use winit::window::Window;

pub struct WindowGpu {
    pub info: wgpu::AdapterInfo,
    pub surface: wgpu::Surface<'static>,
    pub config: wgpu::SurfaceConfiguration,
    pub device: wgpu::Device,
    pub queue: wgpu::Queue,
}

impl WindowGpu {
    pub async fn open(
        window: Arc<Window>,
        backend: wgpu::Backends,
        vsync: bool,
    ) -> Result<Self, String> {
        #[cfg(target_os = "windows")]
        if backend.contains(wgpu::Backends::DX12 | wgpu::Backends::VULKAN) {
            match Self::open_backend(window.clone(), wgpu::Backends::DX12, vsync).await {
                Ok(gpu) => return Ok(gpu),
                Err(dx12) => {
                    return Self::open_backend(window, wgpu::Backends::VULKAN, vsync)
                        .await
                        .map_err(|vulkan| format!("DX12: {dx12}; Vulkan: {vulkan}"))
                }
            }
        }
        Self::open_backend(window, backend, vsync).await
    }
    async fn open_backend(
        window: Arc<Window>,
        backend: wgpu::Backends,
        vsync: bool,
    ) -> Result<Self, String> {
        let size = window.inner_size();
        let gpu = wgpu::Instance::new(&wgpu::InstanceDescriptor {
            backends: backend,
            ..Default::default()
        });
        let surface = gpu.create_surface(window).map_err(|e| e.to_string())?;
        let adapter = gpu
            .request_adapter(&wgpu::RequestAdapterOptions {
                power_preference: wgpu::PowerPreference::HighPerformance,
                compatible_surface: Some(&surface),
                force_fallback_adapter: false,
            })
            .await
            .ok_or_else(|| format!("No presentable GPU adapter for {backend:?}"))?;
        let info = adapter.get_info();
        if info.device_type == wgpu::DeviceType::Cpu {
            return Err(format!("Hardware GPU required. Selected {}", info.name));
        }
        let features = adapter.features() & wgpu::Features::TIMESTAMP_QUERY;
        let limits = wgpu::Limits::default().using_resolution(adapter.limits());
        let (device, queue) = adapter
            .request_device(
                &wgpu::DeviceDescriptor {
                    label: Some("Empire Native"),
                    required_features: features,
                    required_limits: limits,
                    memory_hints: wgpu::MemoryHints::Performance,
                },
                None,
            )
            .await
            .map_err(|e| e.to_string())?;
        let caps = surface.get_capabilities(&adapter);
        let format = caps
            .formats
            .iter()
            .copied()
            .find(|f| {
                matches!(
                    f,
                    wgpu::TextureFormat::Bgra8UnormSrgb | wgpu::TextureFormat::Rgba8UnormSrgb
                )
            })
            .ok_or_else(|| {
                format!(
                    "An 8-bit sRGB window format is required: {:?}",
                    caps.formats
                )
            })?;
        let present_mode = if vsync {
            wgpu::PresentMode::Fifo
        } else {
            [
                wgpu::PresentMode::Immediate,
                wgpu::PresentMode::Mailbox,
                wgpu::PresentMode::Fifo,
            ]
            .into_iter()
            .find(|m| caps.present_modes.contains(m))
            .unwrap_or(wgpu::PresentMode::Fifo)
        };
        let usage =
            wgpu::TextureUsages::RENDER_ATTACHMENT | (caps.usages & wgpu::TextureUsages::COPY_SRC);
        let config = wgpu::SurfaceConfiguration {
            usage,
            format,
            width: size.width.max(1),
            height: size.height.max(1),
            present_mode,
            desired_maximum_frame_latency: 2,
            alpha_mode: caps.alpha_modes[0],
            view_formats: vec![],
        };
        surface.configure(&device, &config);
        Ok(Self {
            info,
            surface,
            config,
            device,
            queue,
        })
    }
}
