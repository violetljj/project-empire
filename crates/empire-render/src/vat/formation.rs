//! A shared, distant infantry mesh. Preserve the full bake, atlas,
//! vertex IDs, footsteps and all four shader paths (including roof ink).
//! High and medium never build or upload the alternate index buffer.
use super::{VatMaterial, VatUnitKind, stride, vat_mesh};
use bevy::{
    camera::ScalingMode,
    gltf::{Gltf, GltfMesh},
    mesh::VertexAttributeValues,
    prelude::*,
};
use empire_client_core::GraphicsQuality;
use std::{collections::HashMap, time::Instant};

mod indices;

#[derive(Resource, Default)]
pub(crate) struct Formation {
    waiting: Vec<Source>,
    outward: HashMap<AssetId<Mesh>, Handle<Mesh>>,
    inward: HashMap<AssetId<Mesh>, Handle<Mesh>>,
    warm: Option<(Handle<Mesh>, Handle<Mesh>)>,
    far: bool,
}

struct Source {
    name: String,
    original: Handle<Mesh>,
    near: Handle<Mesh>,
    offset: u32,
    gait: Vec<[u8; 4]>,
    flex: Vec<u8>,
}

impl Formation {
    /// Keep only a handle to the original source plus five bytes per vertex
    /// until a distant low-quality view actually needs the lighter mesh.
    pub(crate) fn register(
        &mut self,
        name: &str,
        kind: &VatUnitKind,
        gltf: &Gltf,
        primitives: &Assets<GltfMesh>,
        meshes: &Assets<Mesh>,
    ) {
        if kind.bake.params.gait >= kind.bake.params.clip_count
            || std::env::var_os("EMPIRE_LAB_FULL_FORMATION").is_some()
        {
            return;
        }
        let [(near, _)] = kind.parts.as_slice() else {
            return;
        };
        let [(index, offset)] = kind.bake.primitives.as_slice() else {
            return;
        };
        let Some(part) = gltf
            .meshes
            .first()
            .and_then(|file| primitives.get(file))
            .and_then(|mesh| mesh.primitives.get(*index))
        else {
            return;
        };
        let Some(vat) = meshes.get(near) else { return };
        let Some(VertexAttributeValues::Uint8x4(gait)) = vat.attribute(stride::MASK) else {
            return;
        };
        if !vat.contains_attribute(Mesh::ATTRIBUTE_COLOR) {
            return;
        }
        let Some(VertexAttributeValues::Uint32(ids)) = vat.attribute(super::ATTRIBUTE_VAT_ID) else { return };
        // Source indices never reference near-only fittings or edge knots.
        let Some(original) = meshes.get(&part.mesh) else {return;};
        let count = original.count_vertices();
        let (Some(ids),Some(gait))=(ids.get(..count),gait.get(..count)) else {return;};
        self.waiting.push(Source {
            flex: ids.iter().map(|id| (id >> 24) as u8).collect(),
            name: name.to_owned(),
            original: part.mesh.clone(),
            near: near.clone(),
            offset: *offset,
            gait: gait.to_vec(),
        });
    }

    fn build(&mut self, meshes: &mut Assets<Mesh>) {
        // One kind per frame, never a conversion per actor. Give extraction
        // a whole frame to upload a new mesh before switching any instances.
        if let Some((near, far)) = self.warm.take() {
            self.outward.insert(near.id(), far.clone());
            self.inward.insert(far.id(), near);
        }
        let Some(source) = self.waiting.pop() else {
            return;
        };
        let started = Instant::now();
        let Some(mesh) = meshes.get(&source.original) else {
            return;
        };
        let Some(reduced) = indices::reduce(mesh, &source.gait) else {
            return;
        };
        let Some(mut far) = vat_mesh(mesh, source.offset, true) else {
            return;
        };
        let before = mesh.indices().map_or(0, |i| i.len() / 3);
        let after = reduced.len() / 3;
        if let Some(VertexAttributeValues::Uint32(ids)) = far.attribute_mut(super::ATTRIBUTE_VAT_ID) {
            for (id, code) in ids.iter_mut().zip(source.flex) {
                *id |= (code as u32) << 24;
            }
        }
        far.insert_indices(reduced);
        far.insert_attribute(stride::MASK, VertexAttributeValues::Uint8x4(source.gait));
        self.warm = Some((source.near, meshes.add(far)));
        debug!(target:"empire_client::render::formation", "formation detail {} {} -> {} faces cpu_us={}",source.name,before,after,started.elapsed().as_micros());
    }
}

/// In physical pixels: a scaled 4K view should not lose details at the same
/// camera distance. A small hysteresis band avoids swapping on wheel jitter.
fn distant(low: bool, previous: bool, density: f32) -> bool {
    low && density > 0. && density <= if previous { 46. } else { 43. }
}

fn pixels_per_tile(camera: &Camera, projection: &Projection) -> Option<f32> {
    let Projection::Orthographic(ortho) = projection else {
        return None;
    };
    let ScalingMode::FixedVertical { viewport_height } = ortho.scaling_mode else {
        return None;
    };
    Some(camera.physical_viewport_size()?.y as f32 / (viewport_height * ortho.scale))
}

pub(super) fn choose(
    mut state: ResMut<Formation>,
    quality: Res<GraphicsQuality>,
    cameras: Query<(&Camera, &Projection), With<Camera3d>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut parts: Query<&mut Mesh3d, With<MeshMaterial3d<VatMaterial>>>,
) {
    let low = *quality == GraphicsQuality::Low;
    if !low && !state.far {
        return;
    }
    let Ok((camera, projection)) = cameras.single() else {
        return;
    };
    let density = pixels_per_tile(camera, projection).unwrap_or_default();
    let far = distant(low, state.far, density);
    if !far && !state.far {
        return;
    }
    if far && (!state.waiting.is_empty() || state.warm.is_some()) {
        state.build(&mut meshes);
    }
    let swaps = if far { &state.outward } else { &state.inward };
    if !swaps.is_empty() {
        for mut mesh in &mut parts {
            if let Some(next) = swaps.get(&mesh.id()) {
                mesh.0 = next.clone();
            }
        }
    }
    if state.far != far {
        debug!(target:"empire_client::render::formation", "formation far={far} pixels_per_tile={density:.2}");
        state.far = far;
    }
}

#[test]
fn physical_pixels_and_quality_gate_distance_with_hysteresis() {
    assert!(distant(true, false, 720. / 25.));
    assert!(distant(true, false, 720. / 17.));
    assert!(!distant(true, false, 44.));
    assert!(distant(true, true, 44.));
    assert!(!distant(true, true, 720. / 15.));
    assert!(!distant(false, true, 22.));
    assert!(!distant(true, true, 0.));
}
