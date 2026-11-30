use crate::scene::Scene;
use anyhow::{ensure, Result as AnyResult};
use base64::{engine::general_purpose::STANDARD, Engine};
use serde::Deserialize;
use std::fs;

#[derive(Deserialize)]
struct Field {
    width: u32,
    height: u32,
    frames: u32,
    interval: f32,
}

pub struct FogMap {
    texture: wgpu::Texture,
    pub layers: u32,
    pub view: wgpu::TextureView,
    pub sampler: wgpu::Sampler,
}

impl FogMap {
    pub fn new(device: &wgpu::Device, queue: &wgpu::Queue, scene: &Scene) -> Result<Self, String> {
        let (width, height, layers, rgba) = if scene.is_live() {
            let (w, h) = scene.map_size();
            // Two layers keep the legacy visibility shader active. Live mode only
            // reads layer zero; it starts unexplored until the player's first view.
            (w, h, 2, vec![0; (w * h * 8) as usize])
        } else if scene.terrain_variant == "authored" {
            let read = |name| {
                let path = scene.asset_root.join(name);
                fs::read(&path).map_err(|error| format!("{}: {error}", path.display()))
            };
            let field: Field = serde_json::from_slice(&read("fog.json")?)
                .map_err(|error| format!("fog.json: {error}"))?;
            let rgba = read("fog.rgba")?;
            let limits = device.limits();
            if field.width == 0
                || field.width > limits.max_texture_dimension_2d
                || field.height == 0
                || field.height > limits.max_texture_dimension_2d
                || field.frames < 2
                || field.frames > limits.max_texture_array_layers
                || (field.interval - 0.2).abs() > 0.0001
                || ((field.frames - 1) as f32 * field.interval - scene.duration).abs() > 0.0001
                || rgba.len() as u64
                    != 4 * u64::from(field.width)
                        * u64::from(field.height)
                        * u64::from(field.frames)
            {
                return Err(
                    "Recorded player visibility dimensions or timing do not match the scene".into(),
                );
            }
            (field.width, field.height, field.frames, rgba)
        } else {
            // Paired, fully visible render-only scenes carry no fog data.
            (1, 1, 1, vec![255; 4])
        };
        let size = wgpu::Extent3d {
            width,
            height,
            depth_or_array_layers: layers,
        };
        let field = device.create_texture(&wgpu::TextureDescriptor {
            label: Some("recorded player visibility"),
            size,
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: wgpu::TextureFormat::Rgba8Unorm,
            usage: wgpu::TextureUsages::TEXTURE_BINDING | wgpu::TextureUsages::COPY_DST,
            view_formats: &[],
        });
        queue.write_texture(
            field.as_image_copy(),
            &rgba,
            wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(width * 4),
                rows_per_image: Some(height),
            },
            size,
        );
        let view = field.create_view(&wgpu::TextureViewDescriptor {
            dimension: Some(wgpu::TextureViewDimension::D2Array),
            array_layer_count: Some(layers),
            ..Default::default()
        });
        let sampler = device.create_sampler(&wgpu::SamplerDescriptor {
            label: Some("bilinear world-space fog"),
            mag_filter: wgpu::FilterMode::Linear,
            min_filter: wgpu::FilterMode::Linear,
            ..Default::default()
        });
        Ok(Self {
            texture: field,
            view,
            sampler,
            layers,
        })
    }

    pub fn upload_live(&self, queue: &wgpu::Queue, encoded: &str) -> AnyResult<()> {
        let (width, height) = (self.texture.width(), self.texture.height());
        let bytes = STANDARD.decode(encoded)?;
        ensure!(
            bytes.len() == (width * height * 4) as usize,
            "Invalid live fog field size"
        );
        queue.write_texture(
            self.texture.as_image_copy(),
            &bytes,
            wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(width * 4),
                rows_per_image: Some(height),
            },
            wgpu::Extent3d {
                width,
                height,
                depth_or_array_layers: 1,
            },
        );
        Ok(())
    }
}
