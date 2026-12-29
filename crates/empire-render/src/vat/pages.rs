//! A UV seam may have different vertices but exactly the same animation.
//! Preserve both vertices, UVs, tangents and weights. Share a column only
//! when every position and both normal channels agree over the entire bake.
use super::{ATTRIBUTE_VAT_ID, PackedBake, VatBake, VatUnitKind};
use bevy::{
    asset::RenderAssetUsages as Usage,
    ecs::system::SystemParam,
    gltf::{Gltf, GltfMesh},
    image::ImageLoaderSettings,
    mesh::VertexAttributeValues,
    prelude::*,
    render::render_resource::TextureFormat,
    tasks::{AsyncComputeTaskPool, Task, block_on, poll_once},
};
use std::collections::HashMap;
mod installed;

type Pair = (Handle<Image>, Handle<Image>);

#[derive(SystemParam)]
pub(crate) struct Upload<'w> {
    pub assets: Res<'w, AssetServer>,
    pub primitives: Res<'w, Assets<GltfMesh>>,
    packed: Res<'w, Assets<PackedBake>>,
    images: ResMut<'w, Assets<Image>>,
}

pub(crate) struct Atlas(Stage);

enum Stage {
    Portable(Handle<PackedBake>),
    Source(Pair),
    Working(Pair, Task<Pages>),
    Ready(Pair, Vec<u32>),
}

struct Pages {
    positions: Vec<u8>,
    normals: Vec<u8>,
    columns: Vec<u32>,
    width: u32,
    height: u32,
}

fn hold(settings: &mut ImageLoaderSettings) {
    super::bake_texture_settings(settings);
    settings.asset_usage = Usage::MAIN_WORLD;
}

impl Atlas {
    pub(crate) fn request(assets: &AssetServer, key: &str) -> Self {
        // The live inspector can replace one layer without reloading a mesh.
        // Keep the original layout there; never pair across revisions.
        let original = std::env::var("EMPIRE_LAB_SOURCE_ANIMATION").as_deref() == Ok("1");
        let inspecting = std::env::var_os("EMPIRE_REVIEW_ASSET").is_some()
            || std::env::var_os("EMPIRE_HUD_REVIEW_SELECT").is_some()
            || std::env::var("EMPIRE_SCENE").as_deref() == Ok("review")
            || std::env::var("EMPIRE_ASSET_WATCH").as_deref() == Ok("1");
        if original || (assets.watching_for_changes() && inspecting) {
            return Self(Stage::Ready(super::load_bake_textures(assets, key), vec![]));
        }
        let [p, n] = super::bake_texture_paths(key);
        if p.ends_with(".evat") && n.ends_with(".evat") {
            // A dedicated asset identity: the inspector's raw layer handles
            // can never accidentally resolve to images with compact strides.
            return Self(Stage::Portable(assets.load(format!("vat/{key}/vat.json"))));
        }
        if let Some(path) = installed::cached(&super::super::lab::asset_root(), key) {
            return Self(Stage::Portable(assets.load(path)));
        }
        if assets.watching_for_changes() {
            return Self(Stage::Ready(super::load_bake_textures(assets, key), vec![]));
        }
        Self(Stage::Source((
            assets.load_builder().with_settings(hold).load(p),
            assets.load_builder().with_settings(hold).load(n),
        )))
    }

    /// Compact upload is an optimization. If that reader cannot handle
    /// this pair, try the two independent portable layer readers once.
    pub(crate) fn failed(&mut self, assets: &AssetServer, key: &str) -> bool {
        match &self.0 {
            Stage::Portable(handle) => {
                if assets.load_state(handle.id()).is_failed() {
                    warn!("VAT pair for {key} unavailable; retrying the original layer paths");
                    self.0 = Stage::Ready(super::load_bake_textures(assets, key), vec![]);
                }
                false
            }
            Stage::Source((p, n)) | Stage::Working((p, n), _) | Stage::Ready((p, n), _) => {
                assets.load_state(p.id()).is_failed() || assets.load_state(n.id()).is_failed()
            }
        }
    }

    /// Publish both images and the vertex mapping together before any LOD
    /// can be derived. A material may not yet be ready on the next attempt.
    pub(crate) fn prepare(
        &mut self,
        name: &str,
        bake: &mut VatBake,
        gltf: &Gltf,
        meshes: &Assets<Mesh>,
        upload: &mut Upload,
    ) -> Option<Pair> {
        if let Stage::Ready((p, n), _) = &self.0 {
            upload.images.get(p)?;
            upload.images.get(n)?;
            return Some((p.clone(), n.clone()));
        }
        // Procedural rigs also address secondary joints, interpolation
        // anchors and sockets. Match build_unit_kind's plain/direct path.
        let direct = !gltf.named_nodes.contains_key("Hand.L")
            && (gltf.skins.is_empty() || !gltf.named_meshes.contains_key("GuardLOD1"))
            && bake.primitives.as_slice() == [(0, 0)];
        let count = if direct {
            let model = upload.primitives.get(gltf.meshes.first()?)?;
            meshes
                .get(&model.primitives.first()?.mesh)?
                .count_vertices()
        } else {
            0
        };
        let width = bake.params.width as usize;
        let frames = bake.params.total_frames as usize;
        let images = &mut upload.images;
        let (pair, columns, output_width) = match &mut self.0 {
            Stage::Portable(handle) => {
                let data = upload.packed.get(&*handle)?;
                let layout = &data.layout;
                if !direct
                    || count != layout.columns.len()
                    || width != layout.source_width
                    || frames != layout.frames
                {
                    self.0 = Stage::Ready(super::load_bake_textures(&upload.assets, name), vec![]);
                    return None;
                }
                images.get(&data.positions)?;
                images.get(&data.normals)?;
                (
                    (data.positions.clone(), data.normals.clone()),
                    layout.columns.clone(),
                    layout.width as u32,
                )
            }
            Stage::Source((p, n)) => {
                let (a, b) = (images.get(&*p)?, images.get(&*n)?);
                if eligible(a, b, width, frames, count) {
                    let positions = images.get_mut_untracked(&*p)?.data.take()?;
                    let normals = images.get_mut_untracked(&*n)?.data.take()?;
                    let task = AsyncComputeTaskPool::get()
                        .spawn(async move { fold(positions, normals, width, frames, count) });
                    // Raw PNG paths must never resolve to the repacked stride.
                    // Clone just the descriptors (data moved into the job)
                    // and allocate distinct identities for the compact pair.
                    // A rapid reload can still have old material handles.
                    let a = images.get(&*p)?.clone();
                    let b = images.get(&*n)?.clone();
                    self.0 = Stage::Working((images.add(a), images.add(b)), task);
                    return None;
                }
                images.get_mut(&*p)?.asset_usage = Usage::RENDER_WORLD;
                images.get_mut(&*n)?.asset_usage = Usage::RENDER_WORLD;
                ((p.clone(), n.clone()), vec![], width as u32)
            }
            Stage::Working((p, n), task) => {
                let pages = block_on(poll_once(task))?;
                {
                    let mut a = images.get_mut(&*p)?;
                    a.data = Some(pages.positions);
                    a.texture_descriptor.size.width = pages.width;
                    a.texture_descriptor.size.height = pages.height;
                    a.asset_usage = Usage::RENDER_WORLD;
                }
                let mut b = images.get_mut(&*n)?;
                b.data = Some(pages.normals);
                b.texture_descriptor.size.width = pages.width;
                b.texture_descriptor.size.height = pages.height;
                b.texture_descriptor.format = TextureFormat::R16Unorm;
                b.asset_usage = Usage::RENDER_WORLD;
                ((p.clone(), n.clone()), pages.columns, pages.width)
            }
            Stage::Ready(..) => unreachable!("handled above"),
        };
        if std::env::var_os("EMPIRE_VAT_TIMINGS").is_some() {
            let portable = matches!(self.0, Stage::Portable(_));
            let pixels = images
                .get(&pair.0)
                .map_or(0, |p| p.height() as usize * output_width as usize);
            info!(
                "EMPIRE_VAT_READY name={name} packed={portable} pixels={pixels} paired={}",
                !columns.is_empty()
            );
        }
        bake.params.width = output_width;
        bake.params.paired = u32::from(!columns.is_empty());
        self.0 = Stage::Ready(pair.clone(), columns);
        Some(pair)
    }

    pub(crate) fn rekey(&self, kind: &VatUnitKind, meshes: &mut Assets<Mesh>) {
        let Stage::Ready(_, columns) = &self.0 else {
            return;
        };
        if columns.is_empty() {
            return;
        }
        // A single source primitive can be partitioned into several draws
        // (cart body, wheels and cargo). Each keeps its source vertex IDs.
        for (handle, _) in &kind.parts {
            let mesh = meshes
                .get_mut_untracked(handle)
                .expect("freshly constructed VAT mesh");
            let Some(VertexAttributeValues::Uint32(ids)) = mesh.attribute_mut(ATTRIBUTE_VAT_ID)
            else {
                unreachable!("vat_mesh installs u32 vertex IDs")
            };
            rekey_part(ids, columns);
        }
    }
}

fn rekey_part(ids: &mut [u32], columns: &[u32]) {
    // Paired poses use the whole output word for row + column. The input's
    // upper byte is a grip code, not part of the source vertex index.
    for id in ids {
        *id = columns[(*id & 0x00ff_ffff) as usize];
    }
}

fn eligible(p: &Image, n: &Image, width: usize, frames: usize, count: usize) -> bool {
    let a = &p.texture_descriptor;
    let b = &n.texture_descriptor;
    let h = a.size.height as usize;
    width != 0
        && width <= 16384
        && h <= 65535
        && frames != 0
        && count != 0
        && count < 1 << 24
        && a.size == b.size
        && a.size.depth_or_array_layers == 1
        && a.mip_level_count == 1
        && b.mip_level_count == 1
        && width == a.size.width as usize
        && h == count.div_ceil(width) * frames
        && a.format == TextureFormat::Rgba16Unorm
        && b.format == TextureFormat::Rg16Unorm
        && p.data
            .as_ref()
            .is_some_and(|bytes| bytes.len() == width * h * 8)
        && n.data
            .as_ref()
            .is_some_and(|bytes| bytes.len() == width * h * 4)
}

// Cropping 83 columns off a lane boundary can otherwise cost hundreds
// of padded rows. Try smaller pitches without a second full atlas. At the
// start of each output lane the first source must not precede its write.
// Subsequent sources increase by at least one per column and by the old
// (never smaller) pitch per frame. Height never exceeds the source height.
fn pitch(sources: &[usize], width: usize, frames: usize) -> usize {
    let lanes = sources.len().div_ceil(width);
    let tight = sources.len().div_ceil(lanes);
    (tight.next_multiple_of(64)..width)
        .step_by(64)
        .find(|&w| (1..lanes).all(|j| sources[j * w] >= j * w * frames))
        .unwrap_or(width)
}

// The initial pose is a cheap candidate key, not proof of equality.
// Compare ALL later samples. Sweep one lane, frame by frame: walking a
// whole trajectory per vertex instead would jump 32 KiB on every fetch.
fn columns(
    pos: &[[u8; 8]],
    norm: &[[u8; 4]],
    width: usize,
    frames: usize,
    count: usize,
) -> (Vec<usize>, Vec<u32>) {
    let mut first = HashMap::with_capacity(count);
    let mut kept = Vec::with_capacity(count);
    let mut map = Vec::with_capacity(count);
    let mut candidates = Vec::with_capacity(width);
    for offset in (0..count).step_by(width) {
        let base = offset * frames;
        let len = width.min(count - offset);
        candidates.clear();
        for i in 0..len {
            let start = base + i;
            let original = *first
                .entry((pos[start], norm[start]))
                .or_insert((start, offset + i));
            if original.0 != start {
                candidates.push((i, original));
            }
        }
        for f in 1..frames {
            let d = f * width;
            candidates.retain(|&(i, (other, _))| {
                pos[base + i + d] == pos[other + d] && norm[base + i + d] == norm[other + d]
            });
        }
        let mut same = candidates.iter().copied().peekable();
        for i in 0..len {
            let value =
                if let Some((_, (_, source))) = same.next_if(|&(duplicate, _)| duplicate == i) {
                    map[source]
                } else {
                    kept.push(base + i);
                    (kept.len() - 1) as u32
                };
            map.push(value);
        }
    }
    (kept, map)
}

// The alpha component of a position is unused. Store the second normal
// coordinate there and use one R16Unorm channel for the other. Each sample
// remains a 16-bit normalized value; the shadow pass still needs one fetch.
fn fold(
    mut positions: Vec<u8>,
    mut normals: Vec<u8>,
    width: usize,
    frames: usize,
    count: usize,
) -> Pages {
    let pos = positions.as_mut_slice().as_chunks_mut::<8>().0;
    let norm = normals.as_mut_slice().as_chunks_mut::<4>().0;
    let (kept, mut columns) = columns(pos, norm, width, frames, count);
    // Visit output texels in ascending memory order. The representative
    // of column j originally had ID >= j; every read is therefore at or
    // ahead of its write, even at a lane boundary. No second full atlas.
    let out = pitch(&kept, width, frames);
    let xy = normals.as_mut_slice().as_chunks_mut::<2>().0;
    for (lane, sources) in kept.chunks(out).enumerate() {
        for frame in 0..frames {
            let base = (lane * frames + frame) * out;
            for (i, &source) in sources.iter().enumerate() {
                let from = source + frame * width;
                debug_assert!(base + i <= from);
                let mut pixel = pos[from];
                pixel[6..].copy_from_slice(&xy[2 * from + 1]);
                pos[base + i] = pixel;
                xy[base + i] = xy[2 * from];
            }
        }
    }
    let height = kept.len().div_ceil(out) * frames;
    positions.truncate(out * height * 8);
    normals.truncate(out * height * 2);
    for value in &mut columns {
        let i = *value as usize;
        *value = (((i / out) * frames) << 16 | (i % out)) as u32;
    }
    Pages {
        positions,
        normals,
        columns,
        width: out as u32,
        height: height as u32,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn split_draws_follow_their_original_vertices_into_the_packed_atlas() {
        let columns = [0, 0xa000_0001, 0x0004_0002, 0x0004_0002, 0x0008_0000];
        let mut body = [4, 0, 3];
        let mut wheels = [2, 0x9100_0001];
        rekey_part(&mut body, &columns);
        rekey_part(&mut wheels, &columns);
        assert_eq!(body, [columns[4], columns[0], columns[3]]);
        assert_eq!(wheels, [columns[2], columns[1]]);
    }

    #[test]
    fn partial_lanes_crop_only_when_writes_cannot_overtake_unread_poses() {
        let count = 577;
        let frames = 7;
        let width = 256;
        let ix = |i: usize, f: usize| ((i / width) * frames + f) * width + i % width;
        let dense: Vec<_> = (0..count).map(|i| ix(i, 0)).collect();
        assert_eq!(pitch(&dense, width, frames), 256);
        let n = 3 * width * frames;
        let mut p = vec![0; n * 8];
        let mut m = vec![0; n * 4];
        for id in 0..count {
            for f in 0..frames {
                let index = ix(id, f);
                let key = (id / 2) as u16;
                p[8 * index..8 * index + 2].copy_from_slice(&key.to_ne_bytes());
                p[8 * index + 2] = f as u8;
                m[4 * index..4 * index + 4].copy_from_slice(&[f as u8, 0, 1, (key % 255) as u8]);
            }
        }
        let pages = fold(p, m, width, frames, count);
        assert_eq!((pages.width, pages.height), (192, 14));
        for (id, &coord) in pages.columns.iter().enumerate() {
            for f in 0..frames {
                let i =
                    ((coord as usize >> 16) + f) * pages.width as usize + (coord & 65535) as usize;
                let key = (id / 2) as u16;
                assert_eq!(pages.positions[i * 8..i * 8 + 2], key.to_ne_bytes());
                assert_eq!(pages.positions[i * 8 + 2], f as u8);
                assert_eq!(pages.positions[i * 8 + 7], (key % 255) as u8);
                assert_eq!(pages.normals[i * 2], f as u8);
            }
        }
    }

    #[test]
    fn every_sample_survives_lane_crossings_partial_rows_and_single_key_differences() {
        // Consecutive duplicates, a repeated later lane, distinct coordinates
        // at the final frame only, a wide middle group and a partial lane.
        let source = [
            0_u8, 0, 0, 0, 1, 1, 0, 2, 3, 4, 5, 6, 7, 8, 8, 5, 7, 8, 1, 0, 9, 10, 11, 4, 4, 2, 1,
        ];
        for width in 1..=13 {
            for frames in [1usize, 2, 5, 17] {
                let samples = source.len().div_ceil(width) * width * frames;
                let mut p = vec![0xaa; samples * 8];
                let mut n = vec![0xbb; samples * 4];
                let offset =
                    |id: usize, frame: usize| ((id / width) * frames + frame) * width + id % width;
                for (i, &value) in source.iter().enumerate() {
                    for f in 0..frames {
                        let t = offset(i, f);
                        // Keys 9 and 10 share only the first frame with 0.
                        let k = if value >= 9 { 0 } else { value };
                        p[t * 8..][..8].copy_from_slice(&[k, 1, 2, f as u8, 254, 0, 255, 255]);
                        n[t * 4..][..4].copy_from_slice(&[k * 7, 0, 128, f as u8]);
                        if f + 1 == frames {
                            if value == 9 {
                                p[t * 8 + 5] = 1;
                            }
                            if value == 10 {
                                n[t * 4 + 3] = 255;
                            }
                            if value == 11 {
                                n[t * 4 + 1] = 1;
                            }
                        }
                    }
                }
                let pages = fold(p.clone(), n.clone(), width, frames, source.len());
                assert_eq!(pages.columns[0], pages.columns[6]);
                assert_ne!(pages.columns[0], pages.columns[21]);
                assert_ne!(pages.columns[0], pages.columns[22]);
                assert_ne!(pages.columns[0], pages.columns[20]);
                for (i, &column) in pages.columns.iter().enumerate() {
                    for f in 0..frames {
                        let old = offset(i, f);
                        let new = ((column as usize >> 16) + f) * pages.width as usize
                            + (column & 65535) as usize;
                        assert_eq!(&p[old * 8..][..6], &pages.positions[new * 8..][..6]);
                        assert_eq!(&n[old * 4..][..2], &pages.normals[new * 2..][..2]);
                        assert_eq!(&n[old * 4 + 2..][..2], &pages.positions[new * 8 + 6..][..2]);
                    }
                }
            }
        }
    }
}
