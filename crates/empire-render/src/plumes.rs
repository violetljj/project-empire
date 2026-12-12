//! Soft, lit fans for ground contact. One transparent draw per active system,
//! independent of how many wheels or riders are in sight.
use bevy::asset::RenderAssetUsages;
use bevy::camera::visibility::NoFrustumCulling;
use bevy::light::NotShadowCaster;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;

struct Cloud {
    entity: Entity,
    mesh: Handle<Mesh>,
}

#[derive(Default)]
pub(crate) struct Plumes {
    cloud: Option<Cloud>,
    vertices: Vec<[f32; 3]>,
    colours: Vec<[f32; 4]>,
    indices: Vec<u32>,
}

impl Plumes {
    pub fn puff(&mut self, at: Vec3, radius: f32, height: f32, rgba: [f32; 4]) {
        let Self { vertices, colours, indices, .. } = self;
        let right = Vec3::new(0.707, 0., -0.707);
        let up = Vec3::new(-0.408, 0.816, -0.408);
        let first = vertices.len() as u32;
        vertices.push(at.to_array());
        colours.push(rgba);
        for i in 0..8 {
            let (s, c) = (i as f32 * std::f32::consts::FRAC_PI_4).sin_cos();
            vertices.push((at + right * (radius * c) + up * (height * s)).to_array());
            colours.push([rgba[0], rgba[1], rgba[2], 0.]);
            indices.extend([first, first + 1 + i, first + 1 + (i + 1) % 8]);
        }
    }

    pub fn submit(
        &mut self,
        commands: &mut Commands,
        meshes: &mut Assets<Mesh>,
        materials: &mut Assets<StandardMaterial>,
    ) {
        if self.vertices.is_empty() {
            if let Some(cloud) = self.cloud.take() {
                commands.entity(cloud.entity).despawn();
            }
            return;
        }
        let cloud = self.cloud.get_or_insert_with(|| {
            let mesh = meshes.add(Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::default()));
            let material =
                materials.add(StandardMaterial { alpha_mode: AlphaMode::Blend, perceptual_roughness: 1., ..default() });
            let entity = commands
                .spawn((Mesh3d(mesh.clone()), MeshMaterial3d(material), NoFrustumCulling, NotShadowCaster))
                .id();
            Cloud { entity, mesh }
        });
        let mut mesh = meshes.get_mut(&cloud.mesh).expect("live trail batch");
        mesh.insert_attribute(Mesh::ATTRIBUTE_NORMAL, vec![[0., 1., 0.]; self.vertices.len()]);
        mesh.insert_attribute(Mesh::ATTRIBUTE_POSITION, std::mem::take(&mut self.vertices));
        mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, std::mem::take(&mut self.colours));
        mesh.insert_indices(Indices::U32(std::mem::take(&mut self.indices)));
    }
}
