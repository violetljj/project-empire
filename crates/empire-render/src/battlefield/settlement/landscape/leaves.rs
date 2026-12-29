//! No opaque cones for hedges. The homes, orchard and river edge use the same
//! four botanical cutouts as the hanging gardens. Only the woody cores stay
//! in the opaque mesh; all the soft edges share one fogged, cutout batch.
use super::{Batches, FogExtension, FogParams, FoggedMaterial, MeshBuilder};
use bevy::prelude::*;

const SHEET: &str = "patina/assets/models/botany.png";

#[derive(PartialEq)]
pub(super) struct Spray {
    centre: Vec3,
    across: Vec3,
    up: Vec3,
    column: u8,
    tone: f32,
}

impl MeshBuilder {
    /// Opposed bent planes follow the volume of the branch, not the camera.
    /// Radii, including the lean of the outer leaves, stay inside the bed.
    pub(in crate::battlefield::settlement) fn leaves(
        &mut self,
        centre: Vec3,
        radii: Vec3,
        angle: f32,
        column: u8,
        tone: f32,
    ) {
        for (i, turn) in [0., 1.49].into_iter().enumerate() {
            let dir = Vec2::from_angle(angle + turn);
            let side = Vec3::new(dir.x, 0., dir.y);
            let across = side * radii * 0.94;
            let up = (Vec3::Y + side.cross(Vec3::Y) * 0.22) * radii;
            self.sprays.push(Spray {
                centre,
                across,
                up,
                column: if i == 0 { column } else { 0 },
                tone: tone * if i == 0 { 1. } else { 0.82 },
            });
        }
    }
}

fn cluster<'a>(sprays: impl Iterator<Item = &'a Spray>) -> Option<Mesh> {
    let mut m = MeshBuilder::default();
    let mut uv = Vec::new();
    for s in sprays {
        let id = m.points.len() as u32;
        let axis = s.across.normalize_or(Vec3::X);
        for (side, v) in [(-1., -1.), (1., -1.), (1., 1.), (-1., 1.)] {
            m.points
                .push((s.centre + s.across * side + s.up * v).to_array());
            // Soft, crown-shaped illumination, underside slightly blue-green.
            let n = Vec3::Y + axis * side * (0.43 - 0.19 * v);
            m.normals.push(n.normalize().to_array());
            let tone = s.tone * (0.744 + 0.245 * v);
            m.colours
                .push([tone * 0.97, tone, tone * (1. - v * 0.08), 1.]);
            uv.push([
                (s.column as f32 + 0.5 + 0.487 * side) / 4.,
                0.75 - 0.243 * v,
            ]);
        }
        m.indices.extend([id, id + 1, id + 2, id, id + 2, id + 3]);
    }
    (!m.indices.is_empty()).then(|| m.finish().with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, uv))
}

impl Batches {
    pub(super) fn regrow(
        &mut self,
        commands: &mut Commands,
        meshes: &mut Assets<Mesh>,
        materials: &mut Assets<FoggedMaterial>,
        server: &AssetServer,
    ) {
        if let Some(entity) = self.foliage.take() {
            commands.entity(entity).try_despawn();
        }
        if !crate::actors::v2_exists(SHEET) {
            return;
        }
        let sprays = self
            .bank_leaves
            .iter()
            .chain(&self.commons_leaves)
            .chain(self.blocks.values().flat_map(|b| &b.leaves));
        let Some(mesh) = cluster(sprays) else { return };
        let Some(ground) = self.material.as_ref().and_then(|m| materials.get(m)) else {
            return;
        };
        let extension = FogExtension {
            fog: ground.extension.fog.clone(),
            params: FogParams {
                map: ground.extension.params.map.with_z(0.),
                cut: Vec4::ZERO,
            },
        };
        let leaf = self.leaf_material.get_or_insert_with(|| {
            materials.add(FoggedMaterial {
                base: StandardMaterial {
                    base_color_texture: Some(server.load(SHEET)),
                    alpha_mode: AlphaMode::Mask(0.356),
                    cull_mode: None,
                    perceptual_roughness: 0.98,
                    reflectance: 0.13,
                    ..default()
                },
                extension,
            })
        });
        self.foliage = Some(
            commands
                .spawn((
                    Mesh3d(meshes.add(mesh)),
                    MeshMaterial3d(leaf.clone()),
                    bevy::light::NotShadowCaster,
                ))
                .id(),
        );
    }
}

#[test]
fn clipped_leaf_cards_use_only_the_lower_atlas_row() {
    let mut m = MeshBuilder::default();
    assert!(cluster(m.sprays.iter()).is_none());
    for column in 0..4 {
        m.leaves(Vec3::ZERO, Vec3::ONE, 0.37, column, 1.);
    }
    assert_eq!(m.len(), 16);
    let mesh = cluster(m.sprays.iter()).unwrap();
    assert_eq!(mesh.count_vertices(), 32);
    let Some(bevy::mesh::VertexAttributeValues::Float32x2(uv)) =
        mesh.attribute(Mesh::ATTRIBUTE_UV_0)
    else {
        panic!("missing UVs")
    };
    assert!(
        uv.iter()
            .all(|&[u, v]| (0. ..1.).contains(&u) && (0.50..1.).contains(&v))
    );
}
