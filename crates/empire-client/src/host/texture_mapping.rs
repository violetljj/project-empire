//! Substitute desktop image sources before Bevy decodes the glTF. The glTF loader still owns the
//! material, sampler, UV channel, transform, scene labels, and embedded PNG fallback.
use std::borrow::Cow;
use std::collections::{BTreeMap, BTreeSet};
use std::fmt::Write as _;
use std::path::{Path, PathBuf};

use bevy::asset::{
    AssetLoader, AssetPlugin, LoadContext,
    io::{Reader, file::FileAssetReader},
};
use bevy::gltf::{
    DefaultGltfImageSampler, Gltf, GltfError, GltfLoader, GltfLoaderSettings, GltfPlugin,
    extensions::GltfExtensionHandlers, gltf::binary::Glb,
};
use bevy::image::{
    CompressedImageFormatSupport, CompressedImageFormats, ImageFilterMode, ImageSampler,
};
use bevy::prelude::*;
use serde_json::{Value, json};

mod frame;
mod motion;
mod portable;
mod transport;

#[cfg(test)]
mod read_test;
#[cfg(test)]
#[path = "texture_mapping_test.rs"]
mod tests;

pub(super) struct TextureMappingPlugin;

impl Plugin for TextureMappingPlugin {
    fn build(&self, app: &mut App) {
        app.register_asset_loader(motion::MotionLoader)
            .register_asset_loader(motion::PackedBakeLoader);
        app.add_systems(
            PostUpdate,
            keep_trilinear_anisotropy.after(bevy::asset::AssetEventSystems),
        );
    }

    fn finish(&self, app: &mut App) {
        let config = app.get_added_plugins::<GltfPlugin>()[0];
        let root = FileAssetReader::new(&app.get_added_plugins::<AssetPlugin>()[0].file_path)
            .root_path()
            .clone();
        let world = app.world();
        let formats = world.get_resource::<CompressedImageFormatSupport>();
        // An absent adapter is different from one reporting no BC support.
        let bc = formats
            .filter(|_| world.contains_resource::<bevy::render::renderer::RenderAdapterInfo>())
            .map(|support| support.0.contains(CompressedImageFormats::BC));
        let gltf = GltfLoader {
            supported_compressed_formats: formats.map_or(CompressedImageFormats::NONE, |s| s.0),
            custom_vertex_attributes: config.custom_vertex_attributes.clone(),
            default_sampler: world.resource::<DefaultGltfImageSampler>().get_internal(),
            default_convert_coordinates: config.convert_coordinates,
            default_skinned_mesh_bounds_policy: config.skinned_mesh_bounds_policy,
            default_mesh_compression: config.mesh_compression.clone(),
            extensions: world.resource::<GltfExtensionHandlers>().0.clone(),
        };
        let models = std::fs::read(root.join("texture-formats.json"))
            .ok()
            .and_then(|bytes| serde_json::from_slice::<Value>(&bytes).ok())
            .and_then(|mut value| (value["schemaVersion"] == 1).then(|| value["models"].take()))
            .unwrap_or_default();
        if let Err(problem) = empire_client_core::support::texture_preflight(&root, bc) {
            crate::platform::support::notify(problem);
            app.world_mut().write_message(AppExit::error());
        }
        app.register_asset_loader(MappedGltfLoader { root, models, gltf });
    }
}

// The PNG mip path sets anisotropy to four on trilinear glTF samplers. Keep the same sampler on
// their precomputed replacements without changing Bevy's global sampler or authored point filters.
fn keep_trilinear_anisotropy(
    mut events: MessageReader<AssetEvent<Image>>,
    server: Res<AssetServer>,
    mut images: ResMut<Assets<Image>>,
) {
    for event in events.read() {
        let (AssetEvent::Added { id } | AssetEvent::Modified { id }) = event else {
            continue;
        };
        let Some(path) = server.get_path(*id) else {
            continue;
        };
        let Some(image) = images.get(*id) else {
            continue;
        };
        if !image.texture_descriptor.format.is_compressed() {
            if path.label().is_some() && path.path().extension().is_some_and(|ext| ext == "glb") {
                debug!(target: "empire_client::textures", "Uncompressed glTF image {path} {:?} {} mip levels",
                    image.texture_descriptor.format, image.texture_descriptor.mip_level_count);
            }
            if image.texture_descriptor.mip_level_count == 1 {
                continue;
            }
        }
        let path = path.path();
        if !(path.starts_with("textures/v2") || path.starts_with("models/v2")) {
            continue;
        }
        let ImageSampler::Descriptor(sampler) = &image.sampler else {
            continue;
        };
        if sampler.anisotropy_clamp == 1
            && sampler.min_filter == ImageFilterMode::Linear
            && sampler.mag_filter == ImageFilterMode::Linear
            && sampler.mipmap_filter == ImageFilterMode::Linear
            // The current event already schedules extraction. Don't queue another upload for the
            // following frame, when render-only images no longer have CPU pixels.
            && let Some(image) = images.get_mut_untracked(*id)
            && let ImageSampler::Descriptor(sampler) = &mut image.sampler
        {
            sampler.anisotropy_clamp = 4;
        }
    }
}

#[derive(TypePath)]
#[type_path = "empire"]
struct MappedGltfLoader {
    root: PathBuf,
    models: Value,
    gltf: GltfLoader,
}

impl AssetLoader for MappedGltfLoader {
    type Asset = Gltf;
    type Settings = GltfLoaderSettings;
    type Error = GltfError;

    async fn load(
        &self,
        reader: &mut dyn Reader,
        settings: &GltfLoaderSettings,
        context: &mut LoadContext<'_>,
    ) -> Result<Gltf, GltfError> {
        let mut bytes = Vec::new();
        reader.read_to_end(&mut bytes).await?;
        let bytes = transport::decode(bytes)?;
        let path = context.path().path().to_string_lossy().replace('\\', "/");
        let bc = self
            .gltf
            .supported_compressed_formats
            .contains(CompressedImageFormats::BC);
        if let Some(pages) = self.models[&path]["pngFallbacks"].as_array() {
            let data = portable::resolve(bytes, pages, &self.root, bc, context).await?;
            return GltfLoader::load_gltf(&self.gltf, &data, context, settings).await;
        }
        if bc && let Some(images) = self.models[&path]["images"].as_array() {
            let glb = Glb::from_slice(&bytes)?;
            if let Some((mapped, count)) =
                redirect_images(glb, images, &self.root, settings, context).await
            {
                debug!(target: "empire_client::textures", "{path}: {count} KTX2 bindings, {} -> {} GLB bytes",
                    bytes.len(), mapped.len());
                // The remapped GLB owns every live range. Do not pin the original
                // embedded PNGs while Bevy builds the scene and awaits dependencies.
                drop(bytes);
                return GltfLoader::load_gltf(&self.gltf, &mapped, context, settings).await;
            }
        }
        GltfLoader::load_gltf(&self.gltf, &bytes, context, settings).await
    }
}

// The manifest records image indices; glTF materials reference texture indices, which carry
// independent samplers. A single texture may have both alpha-coverage and ordinary mip variants.
#[derive(Clone)]
struct Slot {
    material: usize,
    pointer: String,
    name: String,
}

fn collect_slots(object: &Value, material: usize, prefix: &str, slots: &mut [Vec<Slot>]) {
    let Some(fields) = object.as_object() else {
        return;
    };
    for (key, value) in fields {
        let name = if prefix.is_empty() {
            key.to_owned()
        } else {
            format!("{prefix}.{key}")
        };
        if key.ends_with("Texture")
            && let Some(index) = value["index"].as_u64()
        {
            if let Some(sites) = slots.get_mut(index as usize) {
                sites.push(Slot {
                    material,
                    pointer: format!("/{}/index", name.replace('.', "/")),
                    name,
                });
            }
        } else {
            collect_slots(value, material, &name, slots);
        }
    }
}

fn png_chunks(bytes: &[u8]) -> Option<String> {
    if !bytes.starts_with(b"\x89PNG\r\n\x1a\n") {
        return None;
    }
    let mut chunks = String::new();
    let mut cursor = 8;
    while cursor < bytes.len() {
        let length = u32::from_be_bytes(bytes.get(cursor..cursor + 4)?.try_into().ok()?) as usize;
        let crc = cursor + 8 + length;
        write!(
            &mut chunks,
            "{:08x}",
            u32::from_be_bytes(bytes.get(crc..crc + 4)?.try_into().ok()?)
        )
        .ok()?;
        cursor = crc + 4;
    }
    Some(chunks)
}

fn source_chunks(doc: &Value, bin: &[u8], index: usize) -> Option<String> {
    let image = &doc["images"][index];
    let view = &doc["bufferViews"][image["bufferView"].as_u64()? as usize];
    let start = view["byteOffset"].as_u64().unwrap_or(0) as usize;
    let length = view["byteLength"].as_u64()? as usize;
    png_chunks(bin.get(start..start.checked_add(length)?)?)
}

fn shared_sampler(file: &str, sampler: &Value, settings: &GltfLoaderSettings) -> bool {
    // Readable crown atlases have their own URI reserved for clamped trilinear sampling.
    let wrapping = if file.ends_with("-canopy-rgba8.ktx2") {
        33071
    } else {
        10497
    };
    !settings.override_sampler
        && settings.default_sampler.is_none()
        && sampler["magFilter"] == 9729
        && sampler["minFilter"] == 9987
        && sampler["wrapS"].as_u64().unwrap_or(10497) == wrapping
        && sampler["wrapT"].as_u64().unwrap_or(10497) == wrapping
}

async fn redirect_images(
    mut glb: Glb<'_>,
    mappings: &[Value],
    root: &Path,
    settings: &GltfLoaderSettings,
    context: &mut LoadContext<'_>,
) -> Option<(Vec<u8>, usize)> {
    let mut doc: Value = serde_json::from_slice(&glb.json).ok()?;
    let textures = doc["textures"].as_array()?.clone();
    let bin = glb.bin.as_ref()?;
    let mut uses = BTreeMap::new();
    for image in mappings {
        let index = image["imageIndex"].as_u64()? as usize;
        let file = image["ktx2"].as_str()?;
        if !root.join(file).is_file()
            || source_chunks(&doc, bin, index).as_deref() != image["pngChunks"].as_str()
        {
            continue;
        }
        for site in image["uses"].as_array()? {
            uses.insert(
                (
                    site["materialIndex"].as_u64()? as usize,
                    site["slot"].as_str()?,
                ),
                (index, file),
            );
        }
    }
    let mut slots = vec![Vec::new(); textures.len()];
    for (material, object) in doc["materials"].as_array()?.iter().enumerate() {
        collect_slots(object, material, "", &mut slots);
    }
    let mut count = 0;
    let mut mapped_images = BTreeMap::new();
    let mut ktx_views = BTreeMap::new();
    for (index, (texture, sites)) in textures.iter().zip(slots).enumerate() {
        let source = texture["source"].as_u64()? as usize;
        let mut groups = BTreeMap::<Option<&str>, Vec<Slot>>::new();
        for site in sites {
            let replacement = uses
                .get(&(site.material, site.name.as_str()))
                .filter(|(expected, _)| *expected == source)
                .map(|(_, file)| *file);
            groups.entry(replacement).or_default().push(site);
        }
        // None sorts first: a slot with a missing BC7 file keeps the original labeled PNG.
        for (group, (file, sites)) in groups.into_iter().enumerate() {
            let Some(file) = file else { continue };
            let sampler = texture["sampler"]
                .as_u64()
                .map_or(&Value::Null, |i| &doc["samplers"][i as usize]);
            let image = if shared_sampler(file, sampler, settings) {
                // Content-addressed external images share a GPU allocation across models. Each mapped
                // GLB lives in models/v2 and these files live relative to the same asset root.
                json!({"uri": format!("../../{file}")})
            } else {
                // Bevy caches external images by path. Keep a distinct label for a different sampler.
                let Ok(data) = context.read_asset_bytes(file.to_owned()).await else {
                    continue;
                };
                let views = doc["bufferViews"].as_array_mut()?;
                let view = views.len();
                views.push(json!({"buffer": 0, "byteLength": data.len()}));
                ktx_views.insert(view, data);
                json!({"bufferView": view, "mimeType": "image/ktx2"})
            };
            let images = doc["images"].as_array_mut()?;
            let new_image = images.len();
            images.push(image);
            mapped_images.insert(source, new_image);
            let mut mapped = texture.clone();
            mapped["source"] = new_image.into();
            let target = if group == 0 {
                doc["textures"][index] = mapped;
                index
            } else {
                let table = doc["textures"].as_array_mut()?;
                table.push(mapped);
                table.len() - 1
            };
            for site in sites {
                *doc["materials"][site.material].pointer_mut(&site.pointer)? = target.into();
            }
            count += 1;
        }
    }
    if count == 0 {
        return None;
    }
    // Keep source image indices valid even for extensions that inspect the glTF document. When the
    // only texture using an embedded PNG now points to a BC7 image, both image entries can share it.
    let mut live_images = BTreeSet::new();
    collect_indices(&doc["textures"], "source", &mut live_images);
    let images = doc["images"].as_array_mut()?;
    for (old, new) in mapped_images {
        if !live_images.contains(&old) {
            images[old] = images[new].clone();
        }
    }
    // Most buildings are >90% embedded PNG. Avoid serializing and importing that payload again.
    // Exported desktop GLBs use a single binary buffer, with all uses expressed through bufferViews.
    glb.bin = Some(Cow::Owned(compact_binary(&mut doc, bin, &ktx_views)?));
    glb.json = Cow::Owned(serde_json::to_vec(&doc).ok()?);
    Some((glb.to_vec().ok()?, count))
}

fn collect_indices(value: &Value, key: &str, indices: &mut BTreeSet<usize>) {
    match value {
        Value::Object(fields) => {
            for (name, child) in fields {
                if name == key
                    && let Some(index) = child.as_u64()
                {
                    indices.insert(index as usize);
                } else {
                    collect_indices(child, key, indices);
                }
            }
        }
        Value::Array(children) => {
            for child in children {
                collect_indices(child, key, indices);
            }
        }
        _ => (),
    }
}

fn compact_binary(doc: &mut Value, bin: &[u8], ktx: &BTreeMap<usize, Vec<u8>>) -> Option<Vec<u8>> {
    if doc["buffers"].as_array()?.len() != 1 || doc["buffers"][0]["uri"].is_string() {
        return None;
    }
    // Meshopt carries offsets into the raw buffer outside the standard bufferView range.
    if doc["extensionsUsed"].as_array().is_some_and(|extensions| {
        extensions
            .iter()
            .any(|ext| ext == "EXT_meshopt_compression" || ext == "KHR_meshopt_compression")
    }) {
        return None;
    }
    let mut live = BTreeSet::new();
    collect_indices(doc, "bufferView", &mut live);
    let mut compact = vec![0; 4];
    for (i, view) in doc["bufferViews"].as_array_mut()?.iter_mut().enumerate() {
        if !live.contains(&i) {
            // Preserve indices of every accessor/extension. Unused entries share a valid four-byte
            // view instead of retaining the original PNG's entire range.
            *view = json!({"buffer":0,"byteOffset":0,"byteLength":4});
            continue;
        }
        let data = match ktx.get(&i) {
            Some(bytes) => bytes.as_slice(),
            None => {
                let offset = view["byteOffset"].as_u64().unwrap_or(0) as usize;
                let size = view["byteLength"].as_u64()? as usize;
                bin.get(offset..offset.checked_add(size)?)?
            }
        };
        compact.resize(compact.len().next_multiple_of(4), 0);
        view["byteOffset"] = compact.len().into();
        compact.extend_from_slice(data);
    }
    doc["buffers"][0]["byteLength"] = compact.len().into();
    Some(compact)
}
