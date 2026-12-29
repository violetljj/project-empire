use super::Id;
use bevy::render::{
    render_phase::{BinnedPhaseItem, BinnedRenderPhase},
    renderer::RenderContext,
};
use bevy::{
    prelude::*,
    render::{
        render_resource::{
            binding_types::{texture_2d, texture_depth_2d},
            *,
        },
        renderer::RenderDevice,
    },
};
use std::collections::HashMap;
use std::sync::atomic::{AtomicBool, Ordering::Relaxed};

const BAKE: Handle<Shader> = bevy::asset::uuid_handle!("bddc6525-5b2d-4be5-9162-a8fe1acd6018");
const COVER: Handle<Shader> = bevy::asset::uuid_handle!("ae05b7b5-60b8-43f9-ab44-8a6686190d23");
const GROUND: Handle<Shader> = bevy::asset::uuid_handle!("a88fbcd4-80cb-4673-92b4-6309170b4439");
const LIGHT: Handle<Shader> = bevy::asset::uuid_handle!("79c020cf-a6f9-45a4-a414-1239d9112b21");
const TRIANGLE: Handle<Shader> = bevy::asset::uuid_handle!("b03f5f82-98ed-4fc7-a4f2-42a39ed4b52f");

pub(super) fn shaders(app: &mut App) {
    let mut shaders = app.world_mut().resource_mut::<Assets<Shader>>();
    for (handle, source, path) in [
        (
            GROUND,
            include_str!("ground.wesl"),
            "embedded://empire_render/grove_ground.wesl",
        ),
        (
            BAKE,
            include_str!("bake.wesl"),
            "embedded://empire_render/grove_bake.wesl",
        ),
        (
            COVER,
            include_str!("cover.wesl"),
            "embedded://empire_render/grove_cover.wesl",
        ),
        (
            LIGHT,
            include_str!("light.wesl"),
            "embedded://empire_render/grove_light.wesl",
        ),
        (
            TRIANGLE,
            include_str!("triangle.wesl"),
            "embedded://empire_render/grove_triangle.wesl",
        ),
    ] {
        shaders
            .insert(handle.id(), Shader::from_wesl(source, path))
            .expect("static shader uuid");
    }
}
pub(super) const LEAF_FORMATS: [TextureFormat; 3] = [
    TextureFormat::Rgb10a2Unorm,
    TextureFormat::Rgba16Float,
    TextureFormat::Rgba16Float,
];

// The last plane is RGBA emission for crowns, but only a single AO
// component for ground. Preserve its fp16 precision without moving
// three zero lanes through memory on every pan and relight.
pub(super) const GROUND_FORMATS: [TextureFormat; 3] =
    [LEAF_FORMATS[0], LEAF_FORMATS[1], TextureFormat::R16Float];

fn layout() -> BindGroupLayoutDescriptor {
    let float = TextureSampleType::Float { filterable: false };
    BindGroupLayoutDescriptor::new(
        "grove_surface",
        &BindGroupLayoutEntries::sequential(
            ShaderStages::FRAGMENT,
            (
                texture_depth_2d(),
                texture_2d(float),
                texture_2d(float),
                texture_2d(float),
            ),
        ),
    )
}

pub(super) struct Surface {
    pub size: UVec2,
    pub depth: TextureView,
    pub colours: [TextureView; 3],
    pub group: BindGroup,
}

impl Surface {
    /// Capture is all-or-nothing. Ordinary draws take over if any render
    /// command fails. Both caches bind the original per-view uniforms.
    pub fn raster<P: BinnedPhaseItem>(
        &self,
        world: &World,
        ctx: &mut RenderContext,
        phase: &BinnedRenderPhase<P>,
        entity: Entity,
        baking: &AtomicBool,
        expected: usize,
    ) -> bool {
        let colours = self.colours.each_ref().map(|tex| {
            Some(RenderPassColorAttachment {
                view: tex,
                depth_slice: None,
                resolve_target: None,
                ops: Operations {
                    load: LoadOp::Clear(default()),
                    store: StoreOp::Store,
                },
            })
        });
        let mut pass = ctx.begin_tracked_render_pass(RenderPassDescriptor {
            label: Some("static material raster"),
            color_attachments: &colours,
            depth_stencil_attachment: Some(RenderPassDepthStencilAttachment {
                view: &self.depth,
                depth_ops: Some(Operations {
                    load: LoadOp::Clear(0.0),
                    store: StoreOp::Store,
                }),
                stencil_ops: None,
            }),
            ..default()
        });
        let receipt = world.resource::<super::receipt::Receipt<P>>();
        receipt.begin(true);
        baking.store(true, Relaxed);
        let result = phase.render(&mut pass, world, entity);
        baking.store(false, Relaxed);
        let complete = result.is_ok() && receipt.complete(expected);
        if !complete {
            debug_once!(
                "Skipping incomplete static surface: {}",
                std::any::type_name::<P>()
            );
        }
        complete
    }

    pub fn new(
        device: &RenderDevice,
        cache: &PipelineCache,
        size: UVec2,
        formats: [TextureFormat; 3],
    ) -> Self {
        let texture = |format| {
            device
                .create_texture(&TextureDescriptor {
                    label: Some("grove_surface"),
                    size: Extent3d {
                        width: size.x,
                        height: size.y,
                        depth_or_array_layers: 1,
                    },
                    mip_level_count: 1,
                    sample_count: 1,
                    dimension: TextureDimension::D2,
                    format,
                    usage: TextureUsages::TEXTURE_BINDING | TextureUsages::RENDER_ATTACHMENT,
                    view_formats: &[],
                })
                .create_view(&default())
        };
        let depth = texture(TextureFormat::Depth32Float);
        let colours = formats.map(texture);
        let group = device.create_bind_group(
            "grove_surface",
            &cache.get_bind_group_layout(&layout()),
            &BindGroupEntries::sequential((&depth, &colours[0], &colours[1], &colours[2])),
        );
        Self {
            size,
            depth,
            colours,
            group,
        }
    }
}

#[derive(Resource, Default)]
pub(super) struct Pipelines {
    pub bake: HashMap<Id, Id>,
    pub cover: HashMap<Id, Id>,
    pub light: HashMap<Id, Id>,
}

impl Pipelines {
    pub fn ready(&mut self, cache: &PipelineCache, depth: Id, colour: Id) -> bool {
        let bake = *self.bake.entry(depth).or_insert_with(|| {
            let mut d = cache.get_render_pipeline_descriptor(depth).clone();
            let f = d.fragment.as_mut().expect("leaf depth prepass");
            f.shader = BAKE;
            // On a depth-only camera the normal belongs to the private
            // leaf surface, not to a new screen-sized prepass attachment.
            if !f.shader_defs.contains(&"NORMAL_PREPASS_OR_DEFERRED_PREPASS".into()) {
                f.shader_defs.push("NORMAL_PREPASS_OR_DEFERRED_PREPASS".into());
            }
            f.targets = LEAF_FORMATS.map(|format| Some(format.into())).into();
            d.label = Some("grove_bake".into());
            cache.queue_render_pipeline(d)
        });
        let cover = *self
            .cover
            .entry(depth)
            .or_insert_with(|| fullscreen(cache, depth, None));
        let light = *self
            .light
            .entry(colour)
            .or_insert_with(|| fullscreen(cache, colour, Some(LIGHT)));
        [bake, cover, light]
            .into_iter()
            .all(|id| cache.get_render_pipeline(id).is_some())
    }
}

fn fullscreen(cache: &PipelineCache, id: Id, lighting: Option<Handle<Shader>>) -> Id {
    let mut d = cache.get_render_pipeline_descriptor(id).clone();
    d.vertex = VertexState {
        shader: TRIANGLE,
        entry_point: Some("vertex".into()),
        ..default()
    };
    d.primitive = PrimitiveState::default();
    let f = d
        .fragment
        .as_mut()
        .expect("leaf pipeline has a fragment stage");
    if let Some(shader) = lighting {
        // Retain the ordinary view, shadow maps, SSAO and fog bind groups.
        // The surface replaces only the instance data in group 2.
        d.layout[2] = layout();
        f.shader = shader;
        d.label = Some("grove_light".into());
    } else {
        d.layout = vec![layout()];
        f.shader = COVER;
        if f.targets.iter().all(Option::is_none) {
            f.shader_defs.push("EMPIRE_Z_ONLY".into());
        }
        d.label = Some("grove_cover".into());
    }
    cache.queue_render_pipeline(d)
}

pub(super) fn ground_pipelines(cache: &PipelineCache, id: Id) -> (Id, Id) {
    let mut d = cache.get_render_pipeline_descriptor(id).clone();
    let f = d.fragment.as_mut().expect("terrain fragment");
    f.shader_defs.push("EMPIRE_TERRAIN_BAKE".into());
    f.targets = GROUND_FORMATS.map(|format| Some(format.into())).into();
    if let Some(depth) = &mut d.depth_stencil {
        depth.depth_write_enabled = Some(true);
        depth.depth_compare = Some(CompareFunction::GreaterEqual);
    }
    d.label = Some("ground_material".into());
    (
        cache.queue_render_pipeline(d),
        fullscreen(cache, id, Some(GROUND)),
    )
}
