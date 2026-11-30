use crate::scene::Scene;
use std::collections::HashMap;
use wgpu::util::DeviceExt;

pub struct Materials {
    pub layout: wgpu::BindGroupLayout,
    pub groups: Vec<wgpu::BindGroup>,
}

#[repr(C)]
#[derive(Clone, Copy, bytemuck::Pod, bytemuck::Zeroable)]
struct Ink {
    color: [f32; 4],
    emissive_metal: [f32; 4],
    rough_cut_normal_ao: [f32; 4],
    flags: [u32; 4],
    uv_sets: [u32; 4],
}

fn texture_layout(device: &wgpu::Device) -> wgpu::BindGroupLayout {
    let mut entries = vec![wgpu::BindGroupLayoutEntry {
        binding: 0,
        visibility: wgpu::ShaderStages::VERTEX_FRAGMENT,
        ty: wgpu::BindingType::Buffer {
            ty: wgpu::BufferBindingType::Uniform,
            has_dynamic_offset: false,
            min_binding_size: None,
        },
        count: None,
    }];
    for binding in 1..=8 {
        let ty = if binding <= 4 {
            wgpu::BindingType::Texture {
                sample_type: wgpu::TextureSampleType::Float { filterable: true },
                view_dimension: wgpu::TextureViewDimension::D2,
                multisampled: false,
            }
        } else {
            wgpu::BindingType::Sampler(wgpu::SamplerBindingType::Filtering)
        };
        entries.push(wgpu::BindGroupLayoutEntry {
            binding,
            ty,
            visibility: wgpu::ShaderStages::FRAGMENT,
            count: None,
        });
    }
    device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
        label: Some("glTF material"),
        entries: &entries,
    })
}

fn sampler(device: &wgpu::Device, address: wgpu::AddressMode) -> wgpu::Sampler {
    device.create_sampler(&wgpu::SamplerDescriptor {
        address_mode_u: address,
        address_mode_v: address,
        mag_filter: wgpu::FilterMode::Linear,
        min_filter: wgpu::FilterMode::Linear,
        mipmap_filter: wgpu::FilterMode::Linear,
        ..Default::default()
    })
}

// Generate the full mip chain once. Sampling and rendering into sRGB views
// performs the correct linear-light reduction for base colour and emissive.
struct MipMapper {
    layout: wgpu::BindGroupLayout,
    pipelines: [wgpu::RenderPipeline; 2],
    sampler: wgpu::Sampler,
}
impl MipMapper {
    fn new(device: &wgpu::Device) -> Self {
        let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("mip generation"),
            source: wgpu::ShaderSource::Wgsl(include_str!("../../shaders/mips.wgsl").into()),
        });
        let layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("mip source"),
            entries: &[
                wgpu::BindGroupLayoutEntry {
                    binding: 0,
                    visibility: wgpu::ShaderStages::FRAGMENT,
                    ty: wgpu::BindingType::Texture {
                        sample_type: wgpu::TextureSampleType::Float { filterable: true },
                        view_dimension: wgpu::TextureViewDimension::D2,
                        multisampled: false,
                    },
                    count: None,
                },
                wgpu::BindGroupLayoutEntry {
                    binding: 1,
                    visibility: wgpu::ShaderStages::FRAGMENT,
                    ty: wgpu::BindingType::Sampler(wgpu::SamplerBindingType::Filtering),
                    count: None,
                },
            ],
        });
        let pipe_layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
            label: Some("mip generator"),
            bind_group_layouts: &[&layout],
            push_constant_ranges: &[],
        });
        let pipelines = [
            wgpu::TextureFormat::Rgba8Unorm,
            wgpu::TextureFormat::Rgba8UnormSrgb,
        ]
        .map(|format| {
            device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                label: Some("mip generator"),
                layout: Some(&pipe_layout),
                vertex: wgpu::VertexState {
                    module: &shader,
                    entry_point: Some("vs"),
                    buffers: &[],
                    compilation_options: Default::default(),
                },
                fragment: Some(wgpu::FragmentState {
                    module: &shader,
                    entry_point: Some("fs"),
                    targets: &[Some(format.into())],
                    compilation_options: Default::default(),
                }),
                primitive: Default::default(),
                depth_stencil: None,
                multisample: Default::default(),
                multiview: None,
                cache: None,
            })
        });
        Self {
            layout,
            pipelines,
            sampler: sampler(device, wgpu::AddressMode::ClampToEdge),
        }
    }

    fn upload(
        &self,
        device: &wgpu::Device,
        queue: &wgpu::Queue,
        encoder: &mut wgpu::CommandEncoder,
        pixels: &[u8],
        width: u32,
        height: u32,
        srgb: bool,
    ) -> wgpu::TextureView {
        let size = wgpu::Extent3d {
            width,
            height,
            depth_or_array_layers: 1,
        };
        let format = if srgb {
            wgpu::TextureFormat::Rgba8UnormSrgb
        } else {
            wgpu::TextureFormat::Rgba8Unorm
        };
        let levels = width.max(height).ilog2() + 1;
        let tex = device.create_texture(&wgpu::TextureDescriptor {
            label: Some("glTF texture"),
            size,
            mip_level_count: levels,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format,
            usage: wgpu::TextureUsages::TEXTURE_BINDING
                | wgpu::TextureUsages::COPY_DST
                | wgpu::TextureUsages::RENDER_ATTACHMENT,
            view_formats: &[],
        });
        queue.write_texture(
            tex.as_image_copy(),
            pixels,
            wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(width * 4),
                rows_per_image: Some(height),
            },
            size,
        );
        let views: Vec<_> = (0..levels)
            .map(|level| {
                tex.create_view(&wgpu::TextureViewDescriptor {
                    base_mip_level: level,
                    mip_level_count: Some(1),
                    ..Default::default()
                })
            })
            .collect();
        for pair in views.windows(2) {
            let bg = device.create_bind_group(&wgpu::BindGroupDescriptor {
                label: None,
                layout: &self.layout,
                entries: &[
                    wgpu::BindGroupEntry {
                        binding: 0,
                        resource: wgpu::BindingResource::TextureView(&pair[0]),
                    },
                    wgpu::BindGroupEntry {
                        binding: 1,
                        resource: wgpu::BindingResource::Sampler(&self.sampler),
                    },
                ],
            });
            let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                label: Some("texture mip"),
                color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                    view: &pair[1],
                    resolve_target: None,
                    ops: wgpu::Operations {
                        load: wgpu::LoadOp::Clear(wgpu::Color::TRANSPARENT),
                        store: wgpu::StoreOp::Store,
                    },
                })],
                depth_stencil_attachment: None,
                occlusion_query_set: None,
                timestamp_writes: None,
            });
            pass.set_pipeline(&self.pipelines[srgb as usize]);
            pass.set_bind_group(0, &bg, &[]);
            pass.draw(0..3, 0..1);
        }
        tex.create_view(&Default::default())
    }
}

impl Materials {
    pub fn new(device: &wgpu::Device, queue: &wgpu::Queue, scene: &Scene) -> Result<Self, String> {
        let layout = texture_layout(device);
        let mips = MipMapper::new(device);
        let mut encoder = device.create_command_encoder(&Default::default());
        let white = mips.upload(device, queue, &mut encoder, &[255; 4], 1, 1, false);
        let normal = mips.upload(
            device,
            queue,
            &mut encoder,
            &[128, 128, 255, 255],
            1,
            1,
            false,
        );
        let repeat = sampler(device, wgpu::AddressMode::Repeat);
        let clamp = sampler(device, wgpu::AddressMode::ClampToEdge);
        let mut cache = HashMap::new();
        let mut pending_uploads = 0;
        let mut groups = Vec::with_capacity(scene.materials.len());
        for m in &scene.materials {
            let source = [
                m.base_texture,
                m.normal_texture,
                m.orm_texture,
                m.emissive_texture,
            ];
            for (slot, id) in source.iter().copied().enumerate() {
                let Some(id) = id else { continue };
                let srgb = matches!(slot, 0 | 3);
                if let std::collections::hash_map::Entry::Vacant(entry) = cache.entry((id, srgb)) {
                    let path = scene
                        .textures
                        .get(id as usize)
                        .ok_or("Invalid material texture ID")?;
                    let img = image::open(path)
                        .map_err(|e| format!("{}: {e}", path.display()))?
                        .into_rgba8();
                    entry.insert(mips.upload(
                        device,
                        queue,
                        &mut encoder,
                        img.as_raw(),
                        img.width(),
                        img.height(),
                        srgb,
                    ));
                    pending_uploads += 1;
                    // Each mip pass holds a transient bind group until the submission retires.
                    // Bound the startup working set on DX12 when loading the complete match.
                    if pending_uploads == 16 {
                        let next = device.create_command_encoder(&Default::default());
                        queue.submit([std::mem::replace(&mut encoder, next).finish()]);
                        device.poll(wgpu::Maintain::Wait);
                        pending_uploads = 0;
                    }
                }
            }
            // The historical AssetManager applies these overrides after loading
            // glTF models. Keep the raw glTF factors for the paired render replay.
            let production_model =
                scene.terrain_variant == "authored" && !m.team && !m.terrain && !m.pennant;
            let normal_scale = if production_model && m.normal_texture.is_some() {
                1.35
            } else {
                m.normal_scale
            };
            let ao_strength = if production_model && m.ao_strength > 0. {
                m.ao_strength.max(1.3)
            } else {
                m.ao_strength
            };
            let ink = Ink {
                color: m.color,
                emissive_metal: [m.emissive[0], m.emissive[1], m.emissive[2], m.metalness],
                rough_cut_normal_ao: [m.roughness, m.alpha_cutoff, normal_scale, ao_strength],
                flags: [
                    m.team as u32,
                    m.normal_texture.is_some() as u32,
                    m.pennant as u32,
                    m.terrain as u32,
                ],
                uv_sets: m.uv_sets,
            };
            let uniform = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
                label: Some("glTF ink"),
                contents: bytemuck::bytes_of(&ink),
                usage: wgpu::BufferUsages::UNIFORM,
            });
            let mut entries = vec![wgpu::BindGroupEntry {
                binding: 0,
                resource: uniform.as_entire_binding(),
            }];
            for (slot, id) in source.iter().copied().enumerate() {
                let fallback = if slot == 1 { &normal } else { &white };
                let view = id
                    .and_then(|i| cache.get(&(i, matches!(slot, 0 | 3))))
                    .unwrap_or(fallback);
                let clamped = id
                    .and_then(|i| scene.textures_clamp.get(i as usize))
                    .copied()
                    .unwrap_or(false);
                entries.push(wgpu::BindGroupEntry {
                    binding: 1 + slot as u32,
                    resource: wgpu::BindingResource::TextureView(view),
                });
                entries.push(wgpu::BindGroupEntry {
                    binding: 5 + slot as u32,
                    resource: wgpu::BindingResource::Sampler(if clamped {
                        &clamp
                    } else {
                        &repeat
                    }),
                });
            }
            groups.push(device.create_bind_group(&wgpu::BindGroupDescriptor {
                label: Some("glTF ink"),
                layout: &layout,
                entries: &entries,
            }));
        }
        queue.submit([encoder.finish()]);
        Ok(Self { layout, groups })
    }
}
