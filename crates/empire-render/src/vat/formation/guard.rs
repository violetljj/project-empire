//! Authored silhouettes for directly baked infantry. Each GLB supplies three
//! index buffers in LOD0 vertex space. Copy the *prepared* vertex streams,
//! including VAT track numbers, rather than numbering the compact vertices.
use super::pack;
use bevy::{
    gltf::{Gltf, GltfMesh},
    mesh::{MeshVertexAttribute, PrimitiveTopology, VertexAttributeValues, VertexFormat},
    prelude::*,
};
use empire_client_core::GraphicsQuality;

#[derive(Default)]
pub(super) struct Tiers {
    pending: Vec<Pending>,
    ready: Vec<Family>,
    // Resolve any current handle in constant time while the camera moves.
    lookup: bevy::platform::collections::HashMap<AssetId<Mesh>, (usize, usize)>,
    level: usize,
}

struct Pending {
    name: String,
    near: Handle<Mesh>,
    faces: [usize; 4],
    reduced: [Mesh; 3],
}

struct Family {
    name: String,
    meshes: [Handle<Mesh>; 4],
    faces: [usize; 4],
}

fn reduce(vat: &Mesh, source: &Mesh) -> Option<Mesh> {
    let indices = source.indices()?;
    let count = vat.count_vertices();
    if source.primitive_topology() != PrimitiveTopology::TriangleList
        || source.attribute(Mesh::ATTRIBUTE_POSITION) != vat.attribute(Mesh::ATTRIBUTE_POSITION)
        || indices.is_empty()
        || !indices.len().is_multiple_of(3)
        || indices.iter().any(|i| i >= count)
    {
        return None;
    }
    let mut compact = pack::gathered(vat, indices)
        .unwrap_or_else(|| vat.clone().with_inserted_indices(indices.clone()));
    pack_mask(&mut compact);
    Some(compact)
}

// Direct bakes use a binary livery mask. The vertex stage receives the
// same vec4<f32> from UNORM as from floats, with 12 fewer bytes per vertex
// in every pass. Leave graded colours and packed tailoring data untouched.
pub(in crate::vat) fn pack_mask(mesh: &mut Mesh) {
    let Some(VertexAttributeValues::Float32x4(values)) = mesh.attribute(Mesh::ATTRIBUTE_COLOR)
    else {
        return;
    };
    if values.iter().flatten().any(|&v| v != 0. && v != 1.) {
        return;
    }
    let bytes = values
        .iter()
        .map(|v| v.map(|c| if c == 1. { 255 } else { 0 }))
        .collect();
    mesh.insert_attribute(
        MeshVertexAttribute {
            format: VertexFormat::Unorm8x4,
            ..Mesh::ATTRIBUTE_COLOR
        },
        VertexAttributeValues::Unorm8x4(bytes),
    );
}

impl Pending {
    fn read(
        name: &str,
        near: &Handle<Mesh>,
        gltf: &Gltf,
        primitives: &Assets<GltfMesh>,
        meshes: &Assets<Mesh>,
    ) -> Option<Self> {
        let vat = meshes.get(near)?;
        let load = |label: &str| {
            let group = primitives.get(gltf.named_meshes.get(label)?)?;
            let [primitive] = group.primitives.as_slice() else {
                return None;
            };
            reduce(vat, meshes.get(&primitive.mesh)?)
        };
        let reduced = [load("GuardLOD1")?, load("GuardLOD2")?, load("GuardLOD3")?];
        let faces = [vat, &reduced[0], &reduced[1], &reduced[2]]
            .map(|mesh| mesh.indices().map_or(0, |ix| ix.len() / 3));
        if !faces.windows(2).all(|pair| pair[0] > pair[1]) {
            return None;
        }
        Some(Self {
            name: name.to_owned(),
            near: near.clone(),
            faces,
            reduced,
        })
    }

    fn upload(self, meshes: &mut Assets<Mesh>) -> Family {
        let [mid, far, distant] = self.reduced.map(|mesh| meshes.add(mesh));
        Family {
            name: self.name,
            meshes: [self.near, mid, far, distant],
            faces: self.faces,
        }
    }
}

impl Tiers {
    pub(super) fn retain(&mut self, active: &std::collections::HashSet<AssetId<Mesh>>) {
        self.pending.retain(|set| active.contains(&set.near.id()));
        self.ready.retain(|set| active.contains(&set.meshes[0].id()));
        // Vec::retain can move every subsequent family one slot earlier.
        self.lookup.clear();
        for (slot, family) in self.ready.iter().enumerate() {
            for (tier, mesh) in family.meshes.iter().enumerate() {
                self.lookup.insert(mesh.id(), (slot, tier));
            }
        }
    }

    pub(super) fn register(
        &mut self,
        name: &str,
        near: &Handle<Mesh>,
        gltf: &Gltf,
        primitives: &Assets<GltfMesh>,
        meshes: &Assets<Mesh>,
    ) {
        // Render-only meshes lose their CPU data after extraction. Prepare
        // while loading the kind; publish from choose with write access.
        if let Some(set) = Pending::read(name, near, gltf, primitives, meshes) {
            self.pending.push(set);
        } else {
            warn!(target: "empire_client::render::formation", "invalid guard tiers for {name}, retaining LOD0");
        }
    }

    pub(super) fn prepare(
        &mut self,
        quality: GraphicsQuality,
        density: f32,
        meshes: &mut Assets<Mesh>,
    ) -> bool {
        if self.pending.is_empty() && self.ready.is_empty() {
            return false;
        }
        let next = level(quality, self.level, density);
        if self.pending.is_empty() && next == self.level {
            return false;
        }
        for set in self.pending.drain(..) {
            let family = set.upload(meshes);
            for (tier, mesh) in family.meshes.iter().enumerate() {
                self.lookup.insert(mesh.id(), (self.ready.len(), tier));
            }
            self.ready.push(family);
        }
        self.level = next;
        for set in &self.ready {
            debug!(target: "empire_client::render::formation",
                "guard {} tier={} faces={} pixels_per_tile={density:.2} levels={:?}",
                set.name, next, set.faces[next], set.faces);
        }
        true
    }

    pub(super) fn reduced(&self) -> bool {
        self.level != 0
    }

    // Look up any current level: a wheel jump can cross several thresholds,
    // and a reinforcement always enters the world with the near handle.
    #[cfg(test)]
    fn swap(&self, current: AssetId<Mesh>) -> Option<&Handle<Mesh>> {
        self.target(current, None)
    }

    pub(super) fn near(&self) -> bool {
        self.level == 0 && !self.ready.is_empty()
    }

    pub(super) fn target(
        &self,
        current: AssetId<Mesh>,
        framing: Option<super::focus::Framing>,
    ) -> Option<&Handle<Mesh>> {
        let &(family, previous) = self.lookup.get(&current)?;
        let level = framing.map_or(self.level, |f| f.level(previous));
        (previous != level).then_some(&self.ready[family].meshes[level])
    }
}

fn level(quality: GraphicsQuality, previous: usize, density: f32) -> usize {
    if !density.is_finite() || density <= 0. {
        return previous;
    }
    let scale = match quality {
        GraphicsQuality::High => 1.,
        GraphicsQuality::Medium => 1.12,
        GraphicsQuality::Low => 1.25,
    };
    // 1080p at the player zoom limit (eight tiles) must reach LOD0.
    // When zooming back in, demand 10% more pixels to restore the finer tier.
    [118., 72., 38.]
        .into_iter()
        .enumerate()
        .filter(|&(i, limit)| density <= limit * scale * if previous > i { 1.10 } else { 1. })
        .count()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::vat::ATTRIBUTE_VAT_ID;
    use bevy::{
        asset::RenderAssetUsages,
        mesh::{Indices, VertexAttributeValues as V},
    };

    #[test]
    fn zoom_bands_resist_jitter_and_accept_multi_level_jumps() {
        use GraphicsQuality::*;
        for previous in 0..=3 {
            for (density, tier) in [(500., 0), (1080. / 8., 0), (100., 1), (57., 2), (27.69, 3)] {
                assert_eq!(level(High, previous, density), tier);
            }
            assert_eq!(level(High, previous, f32::NAN), previous);
        }
        for (i, edge) in [118., 72., 38.].into_iter().enumerate() {
            assert_eq!(level(High, i, edge * 1.05), i);
            assert_eq!(level(High, i + 1, edge * 1.05), i + 1);
            assert_eq!(level(Low, i, edge * 1.15), i + 1);
        }
    }

    #[test]
    fn only_binary_livery_is_packed_and_the_layout_stays_float_compatible() {
        let mut mesh = Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::default(),
        );
        for v in [0.5, -1., 2.] {
            let source = V::Float32x4(vec![[0., 1., v, 1.]]);
            mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, source.clone());
            pack_mask(&mut mesh);
            assert_eq!(mesh.attribute(Mesh::ATTRIBUTE_COLOR), Some(&source));
        }
        mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, vec![[0., 1., 0., 1.]]);
        pack_mask(&mut mesh);
        assert_eq!(
            mesh.attribute(Mesh::ATTRIBUTE_COLOR),
            Some(&V::Unorm8x4(vec![[0, 255, 0, 255]]))
        );
        let layout = mesh.get_mesh_vertex_buffer_layout(&mut default());
        let input = layout
            .0
            .get_layout(&[Mesh::ATTRIBUTE_COLOR.at_shader_location(5)])
            .expect("mask input");
        assert_eq!(input.attributes[0].format, VertexFormat::Unorm8x4);
        assert_eq!(input.array_stride, 4);
    }

    #[test]
    fn compact_lods_keep_vat_indices_and_reject_bad_topology() {
        let vat = Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::default(),
        )
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, vec![[0.; 3]; 5])
        .with_inserted_attribute(ATTRIBUTE_VAT_ID, vec![12u32, 13, 14, 15, 16]);
        let mut source = vat
            .clone()
            .with_inserted_indices(Indices::U16(vec![3, 4, 1]));
        let lower = reduce(&vat, &source).expect("valid tier");
        assert_eq!(
            lower.attribute(ATTRIBUTE_VAT_ID),
            Some(&V::Uint32(vec![15, 16, 13]))
        );
        source.insert_indices(Indices::U16(vec![3, 4, 5]));
        assert!(reduce(&vat, &source).is_none());
    }

    #[test]
    fn gathered_colours_keep_their_uv_seams_and_encoded_pose_rows() {
        let mut vat = Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::RENDER_WORLD,
        )
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, vec![[0.; 3]; 4])
        .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, vec![[0.; 4], [1.; 4], [0.; 4], [1.; 4]])
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, vec![[0.; 2], [1.; 2], [0.5; 2], [0.; 2]])
        .with_inserted_attribute(ATTRIBUTE_VAT_ID, vec![1u32, 2, 0x7010003, 0x7010003]);
        let source = vat.clone().with_inserted_indices(Indices::U32(vec![3, 2, 0]));
        pack_mask(&mut vat);
        let lower = reduce(&vat, &source).expect("valid tier");
        assert_eq!(lower.asset_usage, RenderAssetUsages::RENDER_WORLD);
        assert_eq!(lower.attribute(ATTRIBUTE_VAT_ID), Some(&V::Uint32(vec![0x7010003, 0x7010003, 1])));
        assert_eq!(lower.attribute(Mesh::ATTRIBUTE_COLOR), Some(&V::Unorm8x4(vec![[255; 4], [0; 4], [0; 4]])));
        assert_eq!(lower.attribute(Mesh::ATTRIBUTE_UV_0), Some(&V::Float32x2(vec![[0.; 2], [0.5; 2], [0.; 2]])));
    }

    #[test]
    fn removing_a_family_reindexes_all_levels_of_the_next() {
        let mut assets = Assets::<Mesh>::default();
        let create = || Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::default());
        let mut tiers = Tiers::default();
        let mut add = |name: &str| Pending {
            name: name.into(),
            near: assets.add(create()),
            faces: [40, 30, 20, 10],
            reduced: std::array::from_fn(|_| create()),
        };
        let old = add("lancer");
        let keep = add("archer");
        let queued = add("scout");
        let (a, b) = (old.near.id(), keep.near.id());
        tiers.pending.extend([old, keep]);
        assert!(tiers.prepare(GraphicsQuality::High, 28., &mut assets));
        let far = tiers.swap(b).expect("distant archer").id();
        tiers.pending.push(queued);
        tiers.retain(&std::collections::HashSet::from([b]));
        assert!(tiers.pending.is_empty() && tiers.swap(a).is_none());
        assert_eq!(tiers.swap(b).expect("retained archer").id(), far);
        assert!(tiers.prepare(GraphicsQuality::High, 500., &mut assets));
        assert_eq!(tiers.swap(far).expect("near archer").id(), b);
    }

    #[test]
    fn switching_levels_also_covers_spawns_and_skips_unrelated_meshes() {
        let mut assets = Assets::<Mesh>::default();
        let create = || {
            Mesh::new(
                PrimitiveTopology::TriangleList,
                RenderAssetUsages::default(),
            )
        };
        let near = assets.add(create());
        let other = assets.add(create());
        let mut tiers = Tiers::default();
        tiers.pending.push(Pending {
            name: "archer".into(),
            near: near.clone(),
            faces: [40, 30, 20, 10],
            reduced: std::array::from_fn(|_| create()),
        });
        let high = GraphicsQuality::High;
        assert!(tiers.prepare(high, 28., &mut assets));
        let far = tiers.swap(near.id()).expect("fresh recruit").id();
        assert!(tiers.swap(far).is_none() && tiers.swap(other.id()).is_none());
        assert!(!tiers.prepare(high, 29., &mut assets));
        assert!(tiers.prepare(high, 100., &mut assets));
        let mid = tiers.swap(far).expect("direct jump").id();
        assert_eq!(tiers.swap(near.id()).expect("new recruit").id(), mid);
        assert!(tiers.prepare(high, 500., &mut assets));
        assert_eq!(tiers.swap(mid).expect("return").id(), near.id());
    }
}
