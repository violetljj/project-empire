use super::{camera, fog::FogMap, pipeline, Materials, Pipelines, Renderer};
use crate::scene::{LiveSnapshot, Scene};
use anyhow::{ensure, Result};

pub(super) fn globals(
    device: &wgpu::Device,
    global_layout: &wgpu::BindGroupLayout,
    uniform: &wgpu::Buffer,
    bones: &wgpu::Buffer,
    fog: &FogMap,
) -> wgpu::BindGroup {
    device.create_bind_group(&wgpu::BindGroupDescriptor {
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
    })
}

#[allow(clippy::too_many_arguments)]
pub(super) fn shadows(
    device: &wgpu::Device,
    scene: &Scene,
    shaders: &Pipelines,
    global_group: &wgpu::BindGroup,
    mats: &Materials,
    vertices: &wgpu::Buffer,
    indices: &wgpu::Buffer,
    instances: &wgpu::Buffer,
    fog_layers: u32,
) -> (wgpu::RenderBundle, u32, u64) {
    let mut bundle = device.create_render_bundle_encoder(&wgpu::RenderBundleEncoderDescriptor {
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
    let (_, _, shadow_frustum) = camera::frame(&scene, 0., [0.; 2], 1., 1., fog_layers);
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
            bundle.set_bind_group(0, global_group, &[]);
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
    let bundle = bundle.finish(&wgpu::RenderBundleDescriptor {
        label: Some("cached shadow draws"),
    });

    (bundle, shadow_draws, shadow_triangles)
}

fn grow(device: &wgpu::Device, buffer: &mut wgpu::Buffer, required: u64) -> bool {
    if required <= buffer.size() {
        return false;
    }
    *buffer = device.create_buffer(&wgpu::BufferDescriptor {
        label: Some("live world capacity"),
        size: required.next_power_of_two(),
        usage: buffer.usage(),
        mapped_at_creation: false,
    });
    true
}

impl Renderer {
    pub fn apply_live(&mut self, snapshot: &LiveSnapshot, reset: bool) -> Result<()> {
        ensure!(
            !reset || snapshot.fog_rgba.is_some(),
            "A full live snapshot needs the player's initial visibility"
        );
        if let Some(fog) = &snapshot.fog_rgba {
            self.fog.upload_live(&self.queue, fog)?;
        }
        if self.scene.update_live(snapshot, reset)? {
            grow(
                &self.device,
                &mut self.instances,
                std::mem::size_of_val(&self.scene.instances[..]) as u64,
            );
            if grow(
                &self.device,
                &mut self.bones,
                std::mem::size_of_val(&self.scene.bones[..]) as u64,
            ) {
                self.global_group = globals(
                    &self.device,
                    &self.global_layout,
                    &self.uniform,
                    &self.bones,
                    &self.fog,
                );
            }
            (self.shadow_bundle, self.shadow_draws, self.shadow_triangles) = shadows(
                &self.device,
                &self.scene,
                &self.shaders,
                &self.global_group,
                &self.mats,
                &self.vertices,
                &self.indices,
                &self.instances,
                self.fog.layers,
            );
            // Motion alone follows the usual 8 Hz update. A jump to a different
            // timeline must immediately invalidate the previous view's depth map.
            if reset {
                self.shadow_slot = None;
            }
        }
        Ok(())
    }

    /// Number of entities currently visible or remembered by the viewer and
    /// how many currently use a fallback visual model.
    pub fn live_counts(&self) -> (usize, usize) {
        self.scene.live_counts()
    }
}
