//! Short-lived dust at the actual wheel contacts. Stored on the cart so no
//! particle survives losing sight of the vehicle or replacing the battlefield.
use super::{ActorMark, Cart};
use bevy::asset::RenderAssetUsages;
use bevy::camera::visibility::NoFrustumCulling;
use bevy::light::NotShadowCaster;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use std::collections::VecDeque;

const LIFE: f32 = 0.94;
const GAP: f32 = 0.23;

struct Puff {
    pos: Vec3,
    birth: f32,
    bias: f32,
}
#[derive(Default)]
pub(super) struct Trail {
    points: VecDeque<Puff>,
    distance: f32,
    opposite: bool,
}
impl Trail {
    pub(super) fn advance(&mut self, at: Vec3, delta: Vec3, step: f32, now: f32) {
        let dir = delta.with_y(0.) / step;
        self.distance += step;
        // Allow the rounding error of a single stride split over several frames.
        while self.distance + 1e-6 >= GAP {
            self.distance = (self.distance - GAP).max(0.);
            let bias = if self.opposite { -1. } else { 1. };
            self.opposite = !self.opposite;
            let pos = at - dir * (self.distance + 0.17) + dir.cross(Vec3::Y) * (bias * 0.30);
            self.points.push_back(Puff { pos, birth: now, bias });
        }
    }
}

pub(crate) struct Dust {
    entity: Entity,
    mesh: Handle<Mesh>,
}

pub(crate) fn road_dust(
    mut commands: Commands,
    time: Res<Time>,
    field: Option<Res<BattlefieldMap>>,
    mut carts: Query<&mut Cart, With<ActorMark>>,
    mut clouds: Local<Option<Dust>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
) {
    let now = time.elapsed_secs();
    let mut vertices = Vec::new();
    let mut colours = Vec::new();
    let mut indices = Vec::new();
    let right = Vec3::new(0.707, 0., -0.707);
    let up = Vec3::new(-0.408, 0.816, -0.408);
    for mut cart in &mut carts {
        let trail = &mut cart.trail.points;
        while trail.front().is_some_and(|p| now - p.birth >= LIFE) {
            trail.pop_front();
        }
        for puff in trail.iter() {
            if field
                .as_ref()
                .is_some_and(|f| crate::battlefield::water_surface(&f.document, puff.pos.x, puff.pos.z).is_some())
            {
                continue;
            }
            let age = (now - puff.birth) / LIFE;
            let radius = 0.082 + age * 0.158;
            let drift = Vec3::new(0.087, 0.125 + puff.bias * 0.029, 0.058);
            let at = puff.pos + Vec3::Y * 0.057 + drift * age;
            let first = vertices.len() as u32;
            vertices.push(at.to_array());
            colours.push([0.425, 0.321, 0.197, 0.34 * (1. - age).powi(2)]);
            for i in 0..8 {
                let (s, c) = (i as f32 * std::f32::consts::FRAC_PI_4).sin_cos();
                vertices.push((at + radius * (right * c + up * s * 0.67)).to_array());
                colours.push([0.52, 0.42, 0.32, 0.]);
                indices.extend([first, first + 1 + i, first + 1 + (i + 1) % 8]);
            }
        }
    }
    if vertices.is_empty() {
        if let Some(cloud) = clouds.take() {
            commands.entity(cloud.entity).despawn();
        }
        return;
    }
    let cloud = clouds.get_or_insert_with(|| {
        let mesh = meshes.add(Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::default()));
        let material =
            materials.add(StandardMaterial { alpha_mode: AlphaMode::Blend, perceptual_roughness: 1., ..default() });
        let entity =
            commands.spawn((Mesh3d(mesh.clone()), MeshMaterial3d(material), NoFrustumCulling, NotShadowCaster)).id();
        Dust { entity, mesh }
    });
    let mut mesh = meshes.get_mut(&cloud.mesh).expect("live trail batch");
    mesh.insert_attribute(Mesh::ATTRIBUTE_NORMAL, vec![[0., 1., 0.]; vertices.len()]);
    mesh.insert_attribute(Mesh::ATTRIBUTE_POSITION, vertices);
    mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, colours);
    mesh.insert_indices(Indices::U32(indices));
}

#[test]
fn alternating_contacts_follow_distance_not_frame_count() {
    let mut trail = Trail::default();
    trail.advance(Vec3::Z * 0.69, Vec3::Z * 0.69, 0.69, 0.);
    assert_eq!(trail.points.len(), 3);
    for (i, point) in trail.points.iter().enumerate() {
        assert!((point.pos.z - ((i + 1) as f32 * GAP - 0.17)).abs() < 0.0001);
        assert_eq!(point.pos.x.is_sign_negative(), i % 2 == 0);
    }
}
