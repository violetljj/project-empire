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
    uv: Vec<[f32; 2]>,
    indices: Vec<u32>,
}

impl Plumes {
    pub fn puff(&mut self, at: Vec3, radius: f32, height: f32, rgba: [f32; 4]) {
        let Self { vertices, colours, uv, indices, .. } = self;
        let right = Vec3::new(0.707, 0., -0.707);
        let up = Vec3::new(-0.408, 0.816, -0.408);
        let first = vertices.len() as u32;
        vertices.push(at.to_array());
        let seed = at.xz() * 0.29;
        uv.push(seed.to_array());
        // The grain's average linear luminance is about one half.
        let rgba = [rgba[0] * 1.96, rgba[1] * 1.96, rgba[2] * 1.96, rgba[3]];
        colours.push(rgba);
        // Break up the identical round airbrush stamps at gallop. A
        // rolled upper lip catches the light while the base stays dirty.
        let curl = (at.x * 12.9 + at.z * 6.3).sin() * 0.16;
        for i in 0..8 {
            let (s, c) = (i as f32 * std::f32::consts::FRAC_PI_4).sin_cos();
            let spread = 1.0 + curl * (3.0 * s - 4.0 * s * s * s);
            vertices.push((at + right * (radius * (c + curl * s)) + up * (height * s * spread)).to_array());
            uv.push((seed + Vec2::new(c, s) * 0.42).to_array());
            let lift = 1.0 + 0.55 * s;
            colours.push([rgba[0] * lift, rgba[1] * lift, rgba[2] * lift, 0.]);
            indices.extend([first, first + 1 + i, first + 1 + (i + 1) % 8]);
        }
    }

    // Set a feathered footprint on the actual terrain triangles. Reuse
    // the lit trail draw, but keep it under the feet, not a camera-facing
    // blur over the ankles. Eight points need no per-actor trig or assets.
    pub fn contact(&mut self, field: &empire_client_core::BattlefieldMap, at: Vec3, radius: f32) {
        const D: f32 = std::f32::consts::FRAC_1_SQRT_2;
        let first = self.vertices.len() as u32;
        self.uv.extend([crate::ruin::Turbulence::CONTACT; 9]);
        self.vertices.push([at.x, at.y + 0.016, at.z]);
        self.colours.push([0.014, 0.009, 0.007, 0.63]);
        let ring = [(1., 0.), (D, -D), (0., -1.), (-D, -D), (-1., 0.), (-D, D), (0., 1.), (D, D)];
        for (i, (x, z)) in ring.into_iter().enumerate() {
            let x = at.x + x * radius;
            let z = at.z + z * radius;
            let y = crate::battlefield::ground_height(&field.document, x, z);
            self.vertices.push([x, y + 0.016, z]);
            self.colours.push([0.014, 0.009, 0.007, 0.]);
            let i = i as u32;
            self.indices.extend([first, first + 1 + i, first + 1 + (i + 1) % 8]);
        }
    }

    pub fn submit(
        &mut self,
        commands: &mut Commands,
        meshes: &mut Assets<Mesh>,
        materials: &mut Assets<StandardMaterial>,
        weather: &crate::ruin::Turbulence,
    ) {
        if self.vertices.is_empty() {
            if let Some(cloud) = self.cloud.take() {
                commands.entity(cloud.entity).despawn();
            }
            return;
        }
        let cloud = self.cloud.get_or_insert_with(|| {
            let mesh = meshes.add(Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::default()));
            let material = materials.add(StandardMaterial {
                base_color_texture: Some(weather.0.clone()),
                alpha_mode: AlphaMode::Blend,
                perceptual_roughness: 1.,
                reflectance: 0.08,
                ..default()
            });
            let entity = commands
                .spawn((Mesh3d(mesh.clone()), MeshMaterial3d(material), NoFrustumCulling, NotShadowCaster))
                .id();
            Cloud { entity, mesh }
        });
        let mut mesh = meshes.get_mut(&cloud.mesh).expect("live trail batch");
        mesh.insert_attribute(Mesh::ATTRIBUTE_NORMAL, vec![[0., 1., 0.]; self.vertices.len()]);
        mesh.insert_attribute(Mesh::ATTRIBUTE_UV_0, std::mem::take(&mut self.uv));
        mesh.insert_attribute(Mesh::ATTRIBUTE_POSITION, std::mem::take(&mut self.vertices));
        mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, std::mem::take(&mut self.colours));
        mesh.insert_indices(Indices::U32(std::mem::take(&mut self.indices)));
    }
}
