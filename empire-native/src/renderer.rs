#[path = "render/camera.rs"]
mod camera;
#[path = "render/daylight.rs"]
mod daylight;
#[path = "render/fog.rs"]
mod fog;
#[path = "render/materials.rs"]
mod materials;
#[path = "render/pipeline.rs"]
mod pipeline;
#[path = "render/readback.rs"]
mod readback;
#[path = "render/window_gpu.rs"]
mod window_gpu;

use crate::scene::Scene;
use camera::{Frustum, Globals};
use materials::Materials;
use pipeline::{Pipelines, SunShadow};
use readback::{Readback, Timestamp};
use std::{sync::Arc, time::Instant};
use wgpu::util::DeviceExt;
use winit::window::Window;

pub struct FrameResult {
    pub cpu_ms: f64,
    pub acquire_ms: f64,
    pub gpu_ms: Option<f64>,
    pub image: Option<Vec<u8>>,
    pub draws: u32,
    pub triangles: u64,
}
pub struct Renderer {
    pub adapter: wgpu::AdapterInfo,
    pub surface_format: wgpu::TextureFormat,
    pub present_mode: wgpu::PresentMode,
    surface: wgpu::Surface<'static>,
    device: wgpu::Device,
    queue: wgpu::Queue,
    config: wgpu::SurfaceConfiguration,
    depth: wgpu::TextureView,
    shaders: Pipelines,
    global_group: wgpu::BindGroup,
    fog_layers: u32,
    mats: Materials,
    sun: SunShadow,
    uniform: wgpu::Buffer,
    bones: wgpu::Buffer,
    vertices: wgpu::Buffer,
    indices: wgpu::Buffer,
    instances: wgpu::Buffer,
    shadow_bundle: wgpu::RenderBundle,
    shadow_draws: u32,
    shadow_triangles: u64,
    shadow_slot: Option<i64>,
    scene: Scene,
    timestamp: Option<Timestamp>,
}

impl Renderer {
    pub async fn new(
        window: Arc<Window>,
        mut scene: Scene,
        backend: wgpu::Backends,
        vsync: bool,
    ) -> Result<Self, String> {
        let window_gpu::WindowGpu {
            info,
            surface,
            config,
            device,
            queue,
        } = window_gpu::WindowGpu::open(window, backend, vsync).await?;
        let format = config.format;
        let present_mode = config.present_mode;
        let depth = pipeline::depth_view(&device, config.width, config.height, false);
        let sun = SunShadow::new(&device);
        let mats = Materials::new(&device, &queue, &scene)?;
        let global_layout = pipeline::globals_layout(&device);
        let shaders = Pipelines::new(&device, format, &global_layout, &mats.layout, &sun);
        scene.sample(0.);
        let init_buffer = |label, bytes: &[u8], usage| {
            device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
                label: Some(label),
                contents: bytes,
                usage,
            })
        };
        let vertices = init_buffer(
            "vertex stream",
            bytemuck::cast_slice(&scene.vertices),
            wgpu::BufferUsages::VERTEX,
        );
        let indices = init_buffer(
            "index stream",
            bytemuck::cast_slice(&scene.indices),
            wgpu::BufferUsages::INDEX,
        );
        let instances = init_buffer(
            "render instances",
            bytemuck::cast_slice(&scene.instances),
            wgpu::BufferUsages::VERTEX | wgpu::BufferUsages::COPY_DST,
        );
        let bones = init_buffer(
            "bone palettes",
            bytemuck::cast_slice(&scene.bones),
            wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
        );
        scene.vertices = Vec::new();
        scene.indices = Vec::new();
        let uniform = device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("camera and lights"),
            size: std::mem::size_of::<Globals>() as u64,
            usage: wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });
        let fog = fog::FogMap::new(&device, &queue, &scene)?;
        let global_group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("frame"),
            layout: &global_layout,
            entries: &[
                wgpu::BindGroupEntry {
                    binding: 0,
                    resource: uniform.as_entire_binding(),
                },
                wgpu::BindGroupEntry {
                    binding: 1,
                    resource: bones.as_entire_binding(),
                },
                wgpu::BindGroupEntry {
                    binding: 2,
                    resource: wgpu::BindingResource::TextureView(&fog.view),
                },
                wgpu::BindGroupEntry {
                    binding: 3,
                    resource: wgpu::BindingResource::Sampler(&fog.sampler),
                },
            ],
        });
        // The directional light and swept draw bounds are fixed across the capture.
        // Commands are reusable even when actor transforms and bone palettes change.
        let mut bundle =
            device.create_render_bundle_encoder(&wgpu::RenderBundleEncoderDescriptor {
                label: Some("shadow casters"),
                color_formats: &[],
                depth_stencil: Some(wgpu::RenderBundleDepthStencil {
                    format: pipeline::DEPTH,
                    depth_read_only: false,
                    stencil_read_only: true,
                }),
                sample_count: 1,
                multiview: None,
            });
        bundle.set_vertex_buffer(0, vertices.slice(..));
        bundle.set_vertex_buffer(1, instances.slice(..));
        bundle.set_index_buffer(indices.slice(..), wgpu::IndexFormat::Uint32);
        let (_, _, shadow_frustum) = camera::frame(&scene, 0., [0.; 2], 1., 1., fog.layers);
        let (mut shadow_draws, mut shadow_triangles) = (0, 0);
        let mut last = None;
        for d in &scene.draws {
            if !shadow_frustum.intersects(d.bounds_min, d.bounds_max) {
                continue;
            }
            let mat = d.material as usize;
            // Historical pennants receive sunlight and shadows but cast no shadow.
            if scene.materials[mat].pennant {
                continue;
            }
            let double = scene.materials[mat].double_sided as usize;
            if last != Some(double) {
                bundle.set_pipeline(&shaders.shadow[double]);
                bundle.set_bind_group(0, &global_group, &[]);
                last = Some(double);
            }
            bundle.set_bind_group(1, &mats.groups[mat], &[]);
            bundle.draw_indexed(
                d.first_index..d.first_index + d.index_count,
                0,
                d.first_instance..d.first_instance + d.instance_count,
            );
            shadow_draws += 1;
            shadow_triangles += u64::from(d.index_count / 3) * u64::from(d.instance_count);
        }
        let shadow_bundle = bundle.finish(&wgpu::RenderBundleDescriptor {
            label: Some("cached shadow draws"),
        });
        let timestamp = device
            .features()
            .contains(wgpu::Features::TIMESTAMP_QUERY)
            .then(|| Timestamp::new(&device));
        Ok(Self {
            adapter: info,
            surface_format: format,
            present_mode,
            surface,
            device,
            queue,
            config,
            depth,
            shaders,
            global_group,
            fog_layers: fog.layers,
            mats,
            sun,
            uniform,
            bones,
            vertices,
            indices,
            instances,
            shadow_bundle,
            shadow_draws,
            shadow_triangles,
            shadow_slot: None,
            scene,
            timestamp,
        })
    }

    pub fn resize(&mut self, width: u32, height: u32) {
        if width == 0 || height == 0 || (self.config.width == width && self.config.height == height)
        {
            return;
        }
        self.config.width = width;
        self.config.height = height;
        self.surface.configure(&self.device, &self.config);
        self.depth = pipeline::depth_view(&self.device, width, height, false);
    }
    fn main_pass(
        &self,
        encoder: &mut wgpu::CommandEncoder,
        target: &wgpu::TextureView,
        frustum: &Frustum,
        timestamp_writes: Option<wgpu::RenderPassTimestampWrites<'_>>,
    ) -> (u32, u64) {
        let clear = wgpu::Color {
            r: camera::srgb_byte(155) as f64,
            g: camera::srgb_byte(163) as f64,
            b: camera::srgb_byte(139) as f64,
            a: 1.,
        };
        let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
            label: Some("battlefield"),
            color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                view: target,
                resolve_target: None,
                ops: wgpu::Operations {
                    load: wgpu::LoadOp::Clear(clear),
                    store: wgpu::StoreOp::Store,
                },
            })],
            depth_stencil_attachment: Some(wgpu::RenderPassDepthStencilAttachment {
                view: &self.depth,
                depth_ops: Some(wgpu::Operations {
                    load: wgpu::LoadOp::Clear(1.),
                    store: wgpu::StoreOp::Discard,
                }),
                stencil_ops: None,
            }),
            timestamp_writes,
            occlusion_query_set: None,
        });
        pass.set_vertex_buffer(0, self.vertices.slice(..));
        pass.set_vertex_buffer(1, self.instances.slice(..));
        pass.set_index_buffer(self.indices.slice(..), wgpu::IndexFormat::Uint32);
        let (mut draws, mut triangles) = (0, 0);
        let mut last = None;
        for d in &self.scene.draws {
            if !frustum.intersects(d.bounds_min, d.bounds_max) {
                continue;
            }
            let mat = d.material as usize;
            let double = self.scene.materials[mat].double_sided as usize;
            if last != Some(double) {
                pass.set_pipeline(&self.shaders.main[double]);
                pass.set_bind_group(0, &self.global_group, &[]);
                pass.set_bind_group(2, &self.sun.group, &[]);
                last = Some(double);
            }
            pass.set_bind_group(1, &self.mats.groups[mat], &[]);
            pass.draw_indexed(
                d.first_index..d.first_index + d.index_count,
                0,
                d.first_instance..d.first_instance + d.instance_count,
            );
            draws += 1;
            triangles += u64::from(d.index_count / 3) * u64::from(d.instance_count);
        }
        (draws, triangles)
    }
    pub fn draw(
        &mut self,
        seconds: f32,
        camera_offset: [f32; 2],
        zoom: f32,
        capture: bool,
    ) -> Result<FrameResult, String> {
        let started = Instant::now();
        let frame = match self.surface.get_current_texture() {
            Ok(frame) => frame,
            Err(wgpu::SurfaceError::Lost | wgpu::SurfaceError::Outdated) => {
                self.surface.configure(&self.device, &self.config);
                self.surface
                    .get_current_texture()
                    .map_err(|e| e.to_string())?
            }
            Err(e) => return Err(e.to_string()),
        };
        let acquire_ms = started.elapsed().as_secs_f64() * 1000.;
        let cpu = Instant::now();
        let output = frame.texture.create_view(&Default::default());
        self.scene.sample(seconds);
        let (globals, frustum, _) = camera::frame(
            &self.scene,
            seconds,
            camera_offset,
            zoom,
            self.config.width as f32 / self.config.height as f32,
            self.fog_layers,
        );
        self.queue
            .write_buffer(&self.uniform, 0, bytemuck::bytes_of(&globals));
        self.queue
            .write_buffer(&self.bones, 0, bytemuck::cast_slice(&self.scene.bones));
        self.queue.write_buffer(
            &self.instances,
            0,
            bytemuck::cast_slice(&self.scene.instances),
        );
        let mut encoder = self
            .device
            .create_command_encoder(&wgpu::CommandEncoderDescriptor {
                label: Some("native frame"),
            });
        let slot = (seconds * 8.).floor() as i64;
        let shadow = capture || self.shadow_slot != Some(slot);
        let timer = if capture {
            self.timestamp.as_ref()
        } else {
            None
        };
        if shadow {
            let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                label: Some("8Hz directional shadows"),
                color_attachments: &[],
                depth_stencil_attachment: Some(wgpu::RenderPassDepthStencilAttachment {
                    view: &self.sun.depth,
                    depth_ops: Some(wgpu::Operations {
                        load: wgpu::LoadOp::Clear(1.),
                        store: wgpu::StoreOp::Store,
                    }),
                    stencil_ops: None,
                }),
                occlusion_query_set: None,
                timestamp_writes: timer.map(|t| t.writes(true, false)),
            });
            pass.execute_bundles([&self.shadow_bundle]);
            self.shadow_slot = Some(slot);
        }
        let (mut draws, mut triangles) = self.main_pass(
            &mut encoder,
            &output,
            &frustum,
            timer.map(|t| t.writes(!shadow, true)),
        );
        if shadow {
            draws += self.shadow_draws;
            triangles += self.shadow_triangles;
        }
        if let Some(t) = timer {
            t.resolve(&mut encoder);
        }
        let readback = if capture {
            if self.config.usage.contains(wgpu::TextureUsages::COPY_SRC) {
                Some(Readback::encode(&self.device, &mut encoder, &frame.texture))
            } else {
                // Some swapchains restrict copies. The capture-only pass reuses the
                // same snapshot, lighting, GPU buffers, dimensions and sRGB format.
                let tex = self.device.create_texture(&wgpu::TextureDescriptor {
                    label: Some("capture mirror"),
                    size: frame.texture.size(),
                    mip_level_count: 1,
                    sample_count: 1,
                    dimension: wgpu::TextureDimension::D2,
                    format: self.config.format,
                    usage: wgpu::TextureUsages::RENDER_ATTACHMENT | wgpu::TextureUsages::COPY_SRC,
                    view_formats: &[],
                });
                self.main_pass(
                    &mut encoder,
                    &tex.create_view(&Default::default()),
                    &frustum,
                    None,
                );
                Some(Readback::encode(&self.device, &mut encoder, &tex))
            }
        } else {
            None
        };
        self.queue.submit([encoder.finish()]);
        let cpu_ms = cpu.elapsed().as_secs_f64() * 1000.;
        frame.present();
        let image = readback.map(|r| r.read(&self.device)).transpose()?;
        let gpu_ms = timer
            .map(|t| t.read(&self.device, &self.queue))
            .transpose()?
            .flatten();
        Ok(FrameResult {
            cpu_ms,
            acquire_ms,
            gpu_ms,
            image,
            draws,
            triangles,
        })
    }
}
