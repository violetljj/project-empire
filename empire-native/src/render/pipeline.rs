use crate::scene::{Instance, Vertex};

const VERTEX_ATTRIBUTES: [wgpu::VertexAttribute; 8] = wgpu::vertex_attr_array![
    0=>Float32x3, 1=>Float32x3, 2=>Float32x2, 3=>Float32x4,
    4=>Uint16x4, 5=>Float32x4, 6=>Float32x2, 7=>Float32x4,
];
const INSTANCE_ATTRIBUTES: [wgpu::VertexAttribute; 3] = wgpu::vertex_attr_array![
    8=>Float32x4, 9=>Float32x4, 10=>Uint32
];
pub const DEPTH: wgpu::TextureFormat = wgpu::TextureFormat::Depth32Float;
pub const SHADOW_SIZE: u32 = 2048;

pub fn depth_view(
    device: &wgpu::Device,
    width: u32,
    height: u32,
    shadow: bool,
) -> wgpu::TextureView {
    let mut usage = wgpu::TextureUsages::RENDER_ATTACHMENT;
    if shadow {
        usage |= wgpu::TextureUsages::TEXTURE_BINDING;
    }
    device
        .create_texture(&wgpu::TextureDescriptor {
            label: Some(if shadow {
                "directional shadow depth"
            } else {
                "battlefield depth"
            }),
            size: wgpu::Extent3d {
                width,
                height,
                depth_or_array_layers: 1,
            },
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: DEPTH,
            usage,
            view_formats: &[],
        })
        .create_view(&Default::default())
}

pub fn globals_layout(device: &wgpu::Device) -> wgpu::BindGroupLayout {
    device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
        label: Some("world uniforms and bones"),
        entries: &[
            wgpu::BindGroupLayoutEntry {
                binding: 0,
                visibility: wgpu::ShaderStages::VERTEX_FRAGMENT,
                ty: wgpu::BindingType::Buffer {
                    ty: wgpu::BufferBindingType::Uniform,
                    has_dynamic_offset: false,
                    min_binding_size: None,
                },
                count: None,
            },
            wgpu::BindGroupLayoutEntry {
                binding: 1,
                visibility: wgpu::ShaderStages::VERTEX,
                ty: wgpu::BindingType::Buffer {
                    ty: wgpu::BufferBindingType::Storage { read_only: true },
                    has_dynamic_offset: false,
                    min_binding_size: None,
                },
                count: None,
            },
            wgpu::BindGroupLayoutEntry {
                binding: 2,
                visibility: wgpu::ShaderStages::FRAGMENT,
                ty: wgpu::BindingType::Texture {
                    sample_type: wgpu::TextureSampleType::Float { filterable: true },
                    view_dimension: wgpu::TextureViewDimension::D2Array,
                    multisampled: false,
                },
                count: None,
            },
            wgpu::BindGroupLayoutEntry {
                binding: 3,
                visibility: wgpu::ShaderStages::FRAGMENT,
                ty: wgpu::BindingType::Sampler(wgpu::SamplerBindingType::Filtering),
                count: None,
            },
        ],
    })
}

pub struct SunShadow {
    pub layout: wgpu::BindGroupLayout,
    pub group: wgpu::BindGroup,
    pub depth: wgpu::TextureView,
}
impl SunShadow {
    pub fn new(device: &wgpu::Device) -> Self {
        let depth = depth_view(device, SHADOW_SIZE, SHADOW_SIZE, true);
        let sampler = device.create_sampler(&wgpu::SamplerDescriptor {
            label: Some("PCF"),
            mag_filter: wgpu::FilterMode::Linear,
            min_filter: wgpu::FilterMode::Linear,
            compare: Some(wgpu::CompareFunction::LessEqual),
            ..Default::default()
        });
        let layout = device.create_bind_group_layout(&wgpu::BindGroupLayoutDescriptor {
            label: Some("sample shadows"),
            entries: &[
                wgpu::BindGroupLayoutEntry {
                    binding: 0,
                    visibility: wgpu::ShaderStages::FRAGMENT,
                    ty: wgpu::BindingType::Texture {
                        sample_type: wgpu::TextureSampleType::Depth,
                        view_dimension: wgpu::TextureViewDimension::D2,
                        multisampled: false,
                    },
                    count: None,
                },
                wgpu::BindGroupLayoutEntry {
                    binding: 1,
                    visibility: wgpu::ShaderStages::FRAGMENT,
                    ty: wgpu::BindingType::Sampler(wgpu::SamplerBindingType::Comparison),
                    count: None,
                },
            ],
        });
        let group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            layout: &layout,
            label: None,
            entries: &[
                wgpu::BindGroupEntry {
                    binding: 0,
                    resource: wgpu::BindingResource::TextureView(&depth),
                },
                wgpu::BindGroupEntry {
                    binding: 1,
                    resource: wgpu::BindingResource::Sampler(&sampler),
                },
            ],
        });
        Self {
            depth,
            layout,
            group,
        }
    }
}

pub struct Pipelines {
    pub main: [wgpu::RenderPipeline; 2],
    pub shadow: [wgpu::RenderPipeline; 2],
}
impl Pipelines {
    pub fn new(
        device: &wgpu::Device,
        format: wgpu::TextureFormat,
        globals: &wgpu::BindGroupLayout,
        materials: &wgpu::BindGroupLayout,
        sun: &SunShadow,
    ) -> Self {
        let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("battlefield WGSL"),
            source: wgpu::ShaderSource::Wgsl(
                concat!(
                    include_str!("../../shaders/battlefield.wgsl"),
                    "\n",
                    include_str!("../../shaders/production.wgsl"),
                    "\n",
                    include_str!("../../shaders/fog.wgsl"),
                    "\n",
                    include_str!("../../shaders/selection.wgsl")
                )
                .into(),
            ),
        });
        let buffers = [
            wgpu::VertexBufferLayout {
                array_stride: std::mem::size_of::<Vertex>() as u64,
                step_mode: wgpu::VertexStepMode::Vertex,
                attributes: &VERTEX_ATTRIBUTES,
            },
            wgpu::VertexBufferLayout {
                array_stride: std::mem::size_of::<Instance>() as u64,
                step_mode: wgpu::VertexStepMode::Instance,
                attributes: &INSTANCE_ATTRIBUTES,
            },
        ];
        let create = |shadow: bool| {
            let mut groups = vec![globals, materials];
            if !shadow {
                groups.push(&sun.layout);
            }
            let layout = device.create_pipeline_layout(&wgpu::PipelineLayoutDescriptor {
                label: None,
                bind_group_layouts: &groups,
                push_constant_ranges: &[],
            });
            let targets: Vec<_> = if shadow {
                vec![]
            } else {
                vec![Some(format.into())]
            };
            [false, true].map(|double_sided| {
                let cull_mode = if double_sided {
                    None
                } else if shadow {
                    Some(wgpu::Face::Front)
                } else {
                    Some(wgpu::Face::Back)
                };
                device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
                    label: Some(if shadow {
                        "shadow map"
                    } else {
                        "metallic roughness"
                    }),
                    layout: Some(&layout),
                    vertex: wgpu::VertexState {
                        module: &shader,
                        entry_point: Some(if shadow {
                            "vertex_shadow"
                        } else {
                            "vertex_main"
                        }),
                        compilation_options: Default::default(),
                        buffers: &buffers,
                    },
                    primitive: wgpu::PrimitiveState {
                        cull_mode,
                        ..Default::default()
                    },
                    depth_stencil: Some(wgpu::DepthStencilState {
                        format: DEPTH,
                        depth_write_enabled: true,
                        depth_compare: wgpu::CompareFunction::LessEqual,
                        stencil: Default::default(),
                        bias: Default::default(),
                    }),
                    multisample: Default::default(),
                    fragment: Some(wgpu::FragmentState {
                        module: &shader,
                        entry_point: Some(if shadow {
                            "shadow_alpha"
                        } else {
                            "fragment_main"
                        }),
                        compilation_options: Default::default(),
                        targets: &targets,
                    }),
                    multiview: None,
                    cache: None,
                })
            })
        };
        Self {
            main: create(false),
            shadow: create(true),
        }
    }
}
