//! One tactical silhouette per infantry or cavalry kind. The orthographic
//! camera gives all actors the same pixel budget. Reuse the authored bake
//! without close-up attachments, extra edge knots or per-joint frame reads.
use super::{VatMaterial, VatUnitKind, stride, vat_mesh};
use bevy::{
    camera::ScalingMode,
    gltf::{Gltf, GltfMesh},
    mesh::VertexAttributeValues,
    prelude::*,
};
use empire_client_core::GraphicsQuality;
use std::{collections::HashMap, time::Instant};

mod focus;
mod guard;
mod indices;
mod pack;
pub(super) use pack::{gathered, group_faces};
pub(super) use guard::pack_mask;

/// Authored LOD1-3 indices refer to the original vertex order. Only after
/// registration has read all three can the close mesh stream in draw order.
pub(crate) fn localize_near(kind: &VatUnitKind, meshes: &mut Assets<Mesh>) {
    if kind.bake.params.paired == 0 || kind.bake.params.guard_atlas == 0
        || std::env::var("EMPIRE_LAB_ORIGINAL_STREAM").as_deref() == Ok("1")
    {
        return;
    }
    for (handle, _) in &kind.parts {
        if let Some(mesh) = meshes.get_mut_untracked(handle) {
            pack::first_use(mesh);
        }
    }
}

#[derive(Resource, Default)]
pub(crate) struct Formation {
    guard: guard::Tiers,
    crowd: bool,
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
    contact: Vec<u16>,
}

impl Formation {
    /// Mesh IDs can be recycled. Drop both directions of each abandoned
    /// family, as well as work still queued or awaiting GPU extraction.
    pub(crate) fn retain(&mut self, active: &std::collections::HashSet<AssetId<Mesh>>) {
        self.waiting.retain(|s| active.contains(&s.near.id()));
        self.warm = self.warm.take().filter(|(near, _)| active.contains(&near.id()));
        self.outward.retain(|near, _| active.contains(near));
        self.inward.retain(|_, near| active.contains(&near.id()));
        self.guard.retain(active);
    }

    /// Keep only a handle to the original source plus seven bytes per vertex
    /// until the staggered build consumes it.
    pub(crate) fn register(
        &mut self,
        name: &str,
        kind: &VatUnitKind,
        gltf: &Gltf,
        primitives: &Assets<GltfMesh>,
        meshes: &Assets<Mesh>,
    ) {
        if std::env::var_os("EMPIRE_LAB_FULL_FORMATION").is_some() {
            return;
        }
        let [(near, _)] = kind.parts.as_slice() else {
            return;
        };
        if gltf.named_meshes.contains_key("GuardLOD1") {
            self.guard.register(name, near, gltf, primitives, meshes);
            return;
        }
        if kind.bake.params.waist <= 0. {
            return;
        }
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
        let Some(VertexAttributeValues::Uint32x4(form)) = vat.attribute(super::sculpt::FORM) else {
            return;
        };
        if !vat.contains_attribute(Mesh::ATTRIBUTE_COLOR) {
            return;
        }
        let Some(VertexAttributeValues::Uint32(ids)) = vat.attribute(super::ATTRIBUTE_VAT_ID)
        else {
            return;
        };
        // Source indices never reference near-only fittings or edge knots.
        let Some(original) = meshes.get(&part.mesh) else {
            return;
        };
        let count = original.count_vertices();
        let (Some(ids), Some(gait), Some(form)) =
            (ids.get(..count), gait.get(..count), form.get(..count))
        else {
            return;
        };
        let mut gait = gait.to_vec();
        if kind.bake.params.waist > 0.5 {
            // X=0 means horse, not rider. Neither the gaze channel on
            // the rider nor the leg weights of infantry may be erased.
            for mask in &mut gait {
                if mask[0] == 0 {
                    mask[1] = 0;
                }
            }
        }
        self.waiting.push(Source {
            contact: form.iter().map(|v| (v[3] >> 16) as u16).collect(),
            flex: ids.iter().map(|id| (id >> 24) as u8).collect(),
            name: name.to_owned(),
            original: part.mesh.clone(),
            near: near.clone(),
            offset: *offset,
            gait,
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
        // Even when no seam-safe collapse exists (notably some barding),
        // reverting to the authored topology removes all joint-frame loads.
        let reduced = indices::reduce(mesh, &source.gait);
        let Some(mut far) = vat_mesh(mesh, source.offset, true) else {
            return;
        };
        let before = mesh.indices().map_or(0, |i| i.len() / 3);
        let after = reduced.as_ref().map_or(before, |i| i.len() / 3);
        if let Some(VertexAttributeValues::Uint32(ids)) = far.attribute_mut(super::ATTRIBUTE_VAT_ID)
        {
            for (id, code) in ids.iter_mut().zip(source.flex) {
                *id |= (code as u32) << 24;
            }
        }
        if let Some(indices) = reduced {
            far.insert_indices(indices);
        }
        // Zero anchor IDs disable joint reads. Retain contact shading and the
        // close pipeline layout. A second pipeline per pass delays entry
        // to the battlefield and can black out a unit on the first zoom.
        far.insert_attribute(stride::MASK, VertexAttributeValues::Uint8x4(source.gait));
        far.insert_attribute(
            super::sculpt::FORM,
            VertexAttributeValues::Uint32x4(
                source
                    .contact
                    .into_iter()
                    .map(|v| [0, 0, 0, (v as u32) << 16])
                    .collect(),
            ),
        );
        pack::referenced(&mut far);
        self.warm = Some((source.near, meshes.add(far)));
        debug!(target:"empire_client::render::formation", "formation detail {} {} -> {} faces cpu_us={}",source.name,before,after,started.elapsed().as_micros());
    }
}

/// In physical pixels: a scaled 4K view should not lose details at the same
/// camera distance. A small hysteresis band avoids swapping on wheel jitter.
fn distant(quality: GraphicsQuality, previous: bool, density: f32) -> bool {
    let limit = match quality {
        GraphicsQuality::High => 78.,
        GraphicsQuality::Medium => 84.,
        GraphicsQuality::Low => 92.,
    };
    if !density.is_finite() || density <= 0. {
        return previous;
    }
    density <= limit + if previous { 7. } else { 0. }
}

pub(super) fn pixels_per_tile(camera: &Camera, projection: &Projection) -> Option<f32> {
    let Projection::Orthographic(ortho) = projection else {
        return None;
    };
    let ScalingMode::FixedVertical { viewport_height } = ortho.scaling_mode else {
        return None;
    };
    Some(camera.physical_viewport_size()?.y as f32 / (viewport_height * ortho.scale))
}

type Part = (
    &'static mut Mesh3d,
    Option<&'static ChildOf>,
    Has<super::live::Subject>,
);

pub(super) fn choose(
    mut state: ResMut<Formation>,
    quality: Res<GraphicsQuality>,
    cameras: Query<(&Camera, &Projection, &GlobalTransform), With<Camera3d>>,
    roots: Query<focus::Body, focus::Drawn>,
    marks: Option<Res<crate::marks::Marks>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut parts: Query<Part, With<MeshMaterial3d<VatMaterial>>>,
) {
    let Ok((camera, projection, view)) = cameras.single() else {
        return;
    };
    let density = pixels_per_tile(camera, projection).unwrap_or_default();
    let far = distant(*quality, state.far, density);
    let guard_changed = state.guard.prepare(*quality, density, &mut meshes);
    // Only count remastered bodies in this camera, not the whole army.
    // Project the parent rather than the child: transforms propagate later.
    let lens = focus::Lens::new(camera, view, density);
    let was_crowd = state.crowd;
    let mut seen = 0;
    if state.guard.near() && density < 225. {
        for (_, parent, fitted) in &parts {
            if fitted
                && let Some(root) = parent
                && let Ok((pose, _, visible)) = roots.get(root.parent())
                && visible.get()
                && lens.inside(pose.translation)
            {
                seen += 1;
                if seen == 85 {
                    break;
                }
            }
        }
    }
    state.crowd = focus::busy(was_crowd, seen, density);
    if was_crowd != state.crowd {
        debug!(target:"empire_client::render::formation", "close crowd={} in_view_min={seen}", state.crowd);
    }
    // Keep cheap shadow casters outside the camera even after casualties
    // end crowd mode, without reducing visible small groups.
    let framed = state.guard.near() && density > 0.;
    let guard_active = guard_changed || state.guard.reduced() || framed || was_crowd;
    if !far && !state.far && !guard_active {
        return;
    }
    let refresh =
        guard_changed || was_crowd || framed || state.far != far || state.warm.is_some();
    if far && (!state.waiting.is_empty() || state.warm.is_some()) {
        state.build(&mut meshes);
    }
    let swaps = if far { &state.outward } else { &state.inward };
    if !swaps.is_empty() || guard_active {
        for (mut mesh, parent, fitted) in &mut parts {
            if !refresh && !mesh.is_changed() {
                continue;
            }
            let framing = if framed
                && fitted
                && let Some(root) = parent
                && let Ok((pose, actor, _)) = roots.get(root.parent())
            {
                let selected = actor.is_some_and(|a| {
                    marks
                        .as_ref()
                        .is_some_and(|m| m.selected.len() <= 12 && m.selected.contains(&a.id))
                });
                Some(lens.frame(pose.translation, selected).crowd(state.crowd))
            } else {
                None
            };
            if let Some(next) = swaps
                .get(&mesh.id())
                .or_else(|| state.guard.target(mesh.id(), framing))
            {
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
    use GraphicsQuality::*;
    for quality in [High, Medium, Low] {
        assert!(distant(quality, false, 900. / 19.));
        assert!(distant(quality, false, 1080. / 19.));
        assert!(distant(quality, false, 1440. / 19.));
        assert!(!distant(quality, true, 2160. / 19.));
        assert!(!distant(quality, true, 720. / 3.));
        for previous in [true, false] {
            assert_eq!(distant(quality, previous, 0.), previous);
        }
    }
    assert!(!distant(High, false, 81.));
    assert!(distant(High, true, 81.));
    assert!(distant(Medium, false, 81.));
    assert!(distant(Low, false, 88.));
}
