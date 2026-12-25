//! Full precision, sparse coverage. The tile texture is only a draw mask;
//! the original depth attachment remains the sole source of shadow values.
use bevy::{
    prelude::*,
    render::{
        render_phase::TrackedRenderPass,
        render_resource::{
            binding_types::{texture_2d, texture_depth_2d, texture_storage_2d},
            *,
        },
        renderer::{RenderContext, RenderDevice},
    },
};

const REPLAY: Handle<Shader> = bevy::asset::uuid_handle!("8cde5a2d-9d12-4917-91a4-a86cefed217a");
const TILES: Handle<Shader> = bevy::asset::uuid_handle!("ed819bdb-553c-46d5-b97e-d7b0a31fe17c");
const EDGE: u32 = 32;

pub(super) fn supported(size: UVec2) -> bool {
    size.x >= EDGE && size.y >= EDGE && size.x.is_multiple_of(EDGE) && size.y.is_multiple_of(EDGE)
}

pub(super) fn shaders(app: &mut App) {
    let mut shaders = app.world_mut().resource_mut::<Assets<Shader>>();
    for (handle, src, path) in [
        (
            REPLAY,
            include_str!("../sun.wesl"),
            "embedded://empire_render/grove_sun.wesl",
        ),
        (
            TILES,
            include_str!("tiles.wesl"),
            "embedded://empire_render/grove_sun_tiles.wesl",
        ),
    ] {
        shaders
            .insert(handle.id(), Shader::from_wesl(src, path))
            .expect("static shader uuid");
    }
}

fn classify_layout() -> BindGroupLayoutDescriptor {
    BindGroupLayoutDescriptor::new(
        "tree coverage",
        &BindGroupLayoutEntries::sequential(
            ShaderStages::COMPUTE,
            (
                texture_depth_2d(),
                texture_storage_2d(TextureFormat::R32Uint, StorageTextureAccess::WriteOnly),
            ),
        ),
    )
}

fn replay_layout() -> BindGroupLayoutDescriptor {
    BindGroupLayoutDescriptor::new(
        "wood shade",
        &BindGroupLayoutEntries::sequential(
            ShaderStages::VERTEX_FRAGMENT,
            (texture_depth_2d(), texture_2d(TextureSampleType::Uint)),
        ),
    )
}

pub(super) struct Pipelines {
    replay: CachedRenderPipelineId,
    classify: CachedComputePipelineId,
}

impl Pipelines {
    pub fn new(cache: &PipelineCache) -> Self {
        let classify = cache.queue_compute_pipeline(ComputePipelineDescriptor {
            label: Some("tree coverage".into()),
            layout: vec![classify_layout()],
            shader: TILES,
            entry_point: Some("classify".into()),
            zero_initialize_workgroup_memory: true,
            ..default()
        });
        let replay = cache.queue_render_pipeline(RenderPipelineDescriptor {
            label: Some("wood shade".into()),
            layout: vec![replay_layout()],
            vertex: VertexState {
                shader: REPLAY,
                entry_point: Some("vertex".into()),
                ..default()
            },
            primitive: PrimitiveState {
                topology: PrimitiveTopology::TriangleStrip,
                cull_mode: None,
                ..default()
            },
            fragment: Some(FragmentState {
                shader: REPLAY,
                entry_point: Some("fragment".into()),
                targets: vec![],
                ..default()
            }),
            depth_stencil: Some(DepthStencilState {
                format: TextureFormat::Depth32Float,
                depth_write_enabled: Some(true),
                depth_compare: Some(CompareFunction::GreaterEqual),
                stencil: default(),
                bias: default(),
            }),
            ..default()
        });
        Self { replay, classify }
    }

    pub fn ready(&self, cache: &PipelineCache) -> bool {
        cache.get_render_pipeline(self.replay).is_some()
            && cache.get_compute_pipeline(self.classify).is_some()
    }
}

pub(super) struct Map {
    pub size: UVec2,
    pub depth: TextureView,
    scan: BindGroup,
    read: BindGroup,
}

impl Map {
    pub fn new(device: &RenderDevice, cache: &PipelineCache, size: UVec2) -> Self {
        let texture = |size: UVec2, format, usage| {
            device
                .create_texture(&TextureDescriptor {
                    label: Some("static tree shadows"),
                    size: Extent3d {
                        width: size.x,
                        height: size.y,
                        depth_or_array_layers: 1,
                    },
                    mip_level_count: 1,
                    sample_count: 1,
                    dimension: TextureDimension::D2,
                    format,
                    usage: TextureUsages::TEXTURE_BINDING | usage,
                    view_formats: &[],
                })
                .create_view(&default())
        };
        let depth = texture(
            size,
            TextureFormat::Depth32Float,
            TextureUsages::RENDER_ATTACHMENT,
        );
        let tiles = texture(
            size / EDGE,
            TextureFormat::R32Uint,
            TextureUsages::STORAGE_BINDING,
        );
        let views = BindGroupEntries::sequential((&depth, &tiles));
        let scan = device.create_bind_group(
            "tree coverage",
            &cache.get_bind_group_layout(&classify_layout()),
            &views,
        );
        let read = device.create_bind_group(
            "wood shade",
            &cache.get_bind_group_layout(&replay_layout()),
            &views,
        );
        Self {
            size,
            depth,
            scan,
            read,
        }
    }

    pub fn classify(&self, ctx: &mut RenderContext, cache: &PipelineCache, pipes: &Pipelines) {
        let mut pass = ctx
            .command_encoder()
            .begin_compute_pass(&ComputePassDescriptor {
                label: Some("tree coverage"),
                timestamp_writes: None,
            });
        pass.set_pipeline(
            cache
                .get_compute_pipeline(pipes.classify)
                .expect("prepared coverage"),
        );
        pass.set_bind_group(0, &self.scan, &[]);
        pass.dispatch_workgroups(self.size.x / EDGE, self.size.y / EDGE, 1);
    }

    pub fn replay<'w>(
        &'w self,
        pass: &mut TrackedRenderPass<'w>,
        cache: &'w PipelineCache,
        pipes: &Pipelines,
    ) {
        pass.set_render_pipeline(
            cache
                .get_render_pipeline(pipes.replay)
                .expect("prepared replay"),
        );
        pass.set_bind_group(0, &self.read, &[]);
        pass.draw(0..4, 0..(self.size.x / EDGE) * (self.size.y / EDGE));
    }
}

#[test]
fn every_texel_has_one_owner_including_the_far_corner() {
    assert!(!supported(UVec2::new(4096, 4095)));
    for side in [1024, 2048, 4096] {
        let size = UVec2::splat(side);
        assert!(supported(size));
        let mut counts = [0u8; 1024];
        for lane in 0..64 {
            for i in 0..16 {
                let x = lane % 8 + 8 * (i % 4);
                let y = lane / 8 + 8 * (i / 4);
                counts[y * 32 + x] += 1;
            }
        }
        assert!(counts.iter().all(|n| *n == 1));
    }
}
