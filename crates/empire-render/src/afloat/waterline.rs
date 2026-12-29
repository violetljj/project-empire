//! A hull blocks the sky even at anchor, where its wake has faded.
//! One tapered contact patch shared by the fleet. Follow the visible
//! root, never the roll of the rigging or its oars.
use super::{Hull, LIFT, hash};
use bevy::{
    asset::RenderAssetUsages,
    light::NotShadowCaster,
    mesh::{Indices, PrimitiveTopology},
    prelude::*,
};

#[derive(Default)]
pub(super) struct Kit {
    patch: Handle<Mesh>,
    tint: Handle<StandardMaterial>,
}

impl Kit {
    pub(super) fn new(meshes: &mut Assets<Mesh>, materials: &mut Assets<StandardMaterial>) -> Self {
        Self {
            patch: meshes.add(contact()),
            tint: materials.add(StandardMaterial {
                alpha_mode: AlphaMode::Blend,
                unlit: true,
                cull_mode: None,
                ..default()
            }),
        }
    }

    pub(super) fn spawn(&self, commands: &mut Commands, owner: Entity, hull: &Hull) -> Entity {
        let size = Vec3::new(hull.beam_at_water(), 1., hull.half_length);
        commands
            .spawn((
                ChildOf(owner),
                Transform::from_xyz(0., LIFT * 0.45, 0.).with_scale(size),
                Mesh3d(self.patch.clone()),
                MeshMaterial3d(self.tint.clone()),
                NotShadowCaster,
            ))
            .id()
    }
}

fn contact() -> Mesh {
    const STEPS: u16 = 26;
    const WIDTH: u16 = 6;
    let mut vertices = Vec::new();
    let mut colours = Vec::new();
    let mut indices = Vec::new();
    for side in [-1., 1.] {
        for station in 0..=STEPS {
            let z = 2. * station as f32 / STEPS as f32 - 1.;
            let fullness = (1. - z * z) * (1. - 0.18 * z);
            let noise = hash(station.into(), u32::from(side > 0.));
            let breadth = fullness.sqrt() * (0.94 + 0.17 * noise);
            let fade = (2.9 * fullness).min(1.);
            let foam = (noise - 0.56).max(0.) * fade * 0.76;
            let start = vertices.len() as u16;
            for (x, edge) in [
                (0., [0.005, 0.011, 0.012, 0.87 * fade]),
                (0.73, [0.010, 0.021, 0.021, 0.77 * fade]),
                (0.95, [0.018, 0.054, 0.059, 0.56 * fade]),
                (1.07, [0.03 + foam, 0.07 + foam, 0.09 + foam, 0.33 * fade]),
                (1.22, [0.014, 0.044, 0.058, 0.21 * fade]),
                (1.86, [0.014, 0.044, 0.058, 0.]),
            ] {
                vertices.push([side * x * breadth, 0., z * 0.946]);
                colours.push(edge);
            }
            if station > 0 {
                for i in start..start + WIDTH - 1 {
                    let prev = i - WIDTH;
                    indices.extend_from_slice(&[prev, i, i + 1, prev, i + 1, prev + 1]);
                }
            }
        }
    }
    Mesh::new(
        PrimitiveTopology::TriangleList,
        RenderAssetUsages::RENDER_WORLD,
    )
    .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, vec![[0., 1., 0.]; vertices.len()])
    .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, vertices)
    .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, colours)
    .with_inserted_indices(Indices::U16(indices))
}
