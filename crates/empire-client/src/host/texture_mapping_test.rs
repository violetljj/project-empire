use super::*;
use bevy::gltf::{GltfMaterial, gltf::binary::Header};
use bevy::image::{ImageAddressMode, ImageLoader, ImagePlugin};
use bevy::render::render_resource::TextureFormat;
use std::{
    fs, thread,
    time::{Duration, Instant},
};

#[test]
fn discarded_png_does_not_follow_mesh_and_sparse_accessor_into_the_binary() {
    let mut document = json!({
        "buffers":[{"byteLength":4096}],
        "bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":4090},
            {"buffer":0,"byteOffset":4090,"byteLength":3},{"buffer":0,"byteLength":2}],
        "accessors":[{"sparse":{"indices":{"bufferView":1},"values":{"bufferView":2}}}],
        "images":[{"uri":"../../textures/v2/swatch.ktx2"}]
    });
    let mut original = vec![32; 4096];
    original[4090..4093].copy_from_slice(&[1, 2, 3]);
    let extra = BTreeMap::from([(2, vec![5, 6])]);
    let compact = compact_binary(&mut document, &original, &extra).unwrap();
    assert_eq!(compact, [0, 0, 0, 0, 1, 2, 3, 0, 5, 6]);
    assert_eq!(document["bufferViews"][1]["byteOffset"], 4);
    assert_eq!(document["bufferViews"][2]["byteOffset"], 8);
    assert_eq!(document["buffers"][0]["byteLength"], 10);
}

pub(super) struct Scratch(pub(super) PathBuf);
impl Drop for Scratch {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

pub(super) fn setup(id: &str) -> Scratch {
    let root = std::env::temp_dir().join(format!("empire-ktx-{id}-{}", std::process::id()));
    fs::create_dir(&root).expect("test scratch directory must be new");
    fs::create_dir_all(root.join("models/v2")).unwrap();
    fs::create_dir_all(root.join("textures/v2")).unwrap();
    Scratch(root)
}

#[test]
fn desktop_glb_keeps_sampler_transform_and_missing_ktx_fallback() {
    let scratch = setup("test");
    let root = &scratch.0;
    let png = include_bytes!("fixtures/swatch.png");
    let ktx = include_bytes!("fixtures/swatch.ktx2");
    let file = "models/v2/swatch.glb";
    let swatch = "textures/v2/swatch.ktx2";
    fs::write(root.join(swatch), ktx).unwrap();
    let doc = json!({
        "asset":{"version":"2.0"}, "extensionsUsed":["KHR_texture_transform"],
        "buffers":[{"byteLength":png.len()}], "bufferViews":[{"buffer":0,"byteLength":png.len()}],
        "images":[{"bufferView":0,"mimeType":"image/png"}],
        "samplers":[{"magFilter":9729,"minFilter":9987},{"magFilter":9729,"minFilter":9987,"wrapS":33071}],
        "textures":[{"source":0,"sampler":0},{"source":0,"sampler":1},{"source":0,"sampler":0}],
        "materials":[
            {"pbrMetallicRoughness":{"baseColorTexture":{"index":0,"extensions":{"KHR_texture_transform":{"offset":[0.25,0.5]}}}},
              "normalTexture":{"index":2}},
            {"pbrMetallicRoughness":{"baseColorTexture":{"index":1}}}
        ]
    });
    let glb = Glb {
        header: Header {
            magic: *b"glTF",
            version: 2,
            length: 0,
        },
        json: Cow::Owned(serde_json::to_vec(&doc).unwrap()),
        bin: Some(Cow::Borrowed(png)),
    };
    fs::write(root.join(file), glb.to_vec().unwrap()).unwrap();
    fs::write(
        root.join(format!("{file}.meta")),
        r#"(meta_format_version:"1.0",asset:Load(loader:"empire::MappedGltfLoader",settings:()))"#,
    )
    .unwrap();
    let chunks = png_chunks(png).unwrap();
    let mapping = json!({"schemaVersion":1,"models":{file:{"images":[
        {"imageIndex":0,"pngChunks":chunks,"ktx2":swatch,"uses":[
            {"materialIndex":0,"slot":"pbrMetallicRoughness.baseColorTexture"},
            {"materialIndex":1,"slot":"pbrMetallicRoughness.baseColorTexture"}]},
        {"imageIndex":0,"pngChunks":chunks,"ktx2":"textures/v2/missing.ktx2",
         "uses":[{"materialIndex":0,"slot":"normalTexture"}]}
    ]}}});
    fs::write(
        root.join("texture-formats.json"),
        serde_json::to_vec(&mapping).unwrap(),
    )
    .unwrap();
    let (app, handle) = load(root, file, CompressedImageFormats::BC);
    let world = app.world();
    let server = world.resource::<AssetServer>();
    let gltf = world.resource::<Assets<Gltf>>().get(&handle).unwrap();
    let materials = world.resource::<Assets<GltfMaterial>>();
    let front = materials.get(&gltf.materials[0]).unwrap();
    assert_eq!(front.uv_transform.translation, Vec2::new(0.25, 0.5));
    let store = world.resource::<Assets<Image>>();
    let repeated = front.base_color_texture.as_ref().unwrap();
    let fallback = front.normal_map_texture.as_ref().unwrap();
    let clamped = materials
        .get(&gltf.materials[1])
        .unwrap()
        .base_color_texture
        .as_ref()
        .unwrap();
    assert_eq!(
        server.get_path(repeated.id()).unwrap().path(),
        Path::new(swatch)
    );
    assert_eq!(
        server.get_path(fallback.id()).unwrap().label(),
        Some("Texture2")
    );
    assert_eq!(
        store
            .get(fallback)
            .unwrap()
            .texture_descriptor
            .mip_level_count,
        1
    );
    assert_eq!(
        store.get(fallback).unwrap().texture_descriptor.format,
        TextureFormat::Rgba8Unorm
    );
    for (image, address) in [
        (repeated, ImageAddressMode::Repeat),
        (clamped, ImageAddressMode::ClampToEdge),
    ] {
        let image = store.get(image).unwrap();
        assert_eq!(
            image.texture_descriptor.format,
            TextureFormat::Bc7RgbaUnormSrgb
        );
        assert_eq!(image.texture_descriptor.mip_level_count, 3);
        let ImageSampler::Descriptor(sampler) = &image.sampler else {
            panic!("missing glTF sampler")
        };
        assert_eq!(sampler.address_mode_u, address);
        assert_eq!(sampler.anisotropy_clamp, 4);
    }
}

pub(super) fn asset_app(root: &Path, support: CompressedImageFormats) -> App {
    make_app(root, support, false)
}

fn make_app(root: &Path, support: CompressedImageFormats, full_models: bool) -> App {
    let mut app = App::new();
    app.add_plugins((
        MinimalPlugins,
        AssetPlugin {
            file_path: root.to_str().unwrap().into(),
            ..default()
        },
        ImagePlugin::default(),
        GltfPlugin::default(),
        TextureMappingPlugin,
    ));
    app.init_asset::<empire_render::vat::PackedBake>();
    if full_models {
        app.add_plugins((
            bevy::mesh::MeshPlugin,
            bevy::world_serialization::WorldSerializationPlugin,
        ))
        .init_asset::<AnimationClip>();
    }
    app.insert_resource(CompressedImageFormatSupport(support));
    app.register_asset_loader(ImageLoader::new(support));
    app.finish();
    app.cleanup();
    app
}

fn load(root: &Path, file: &'static str, support: CompressedImageFormats) -> (App, Handle<Gltf>) {
    let mut app = asset_app(root, support);
    let handle = load_model(&mut app, file);
    (app, handle)
}

fn load_model(app: &mut App, file: &str) -> Handle<Gltf> {
    let server = app.world().resource::<AssetServer>().clone();
    let handle: Handle<Gltf> = server.load(file.to_owned());
    let start = Instant::now();
    while !server.is_loaded_with_dependencies(handle.id()) {
        assert!(
            !server.load_state(handle.id()).is_failed()
                && start.elapsed() < Duration::from_secs(30),
            "{file} glb state: {:?}",
            server.load_state(handle.id())
        );
        app.update();
        thread::sleep(Duration::from_millis(1));
    }
    app.update();
    handle
}

/// A release test can use a frozen, unmodified control install even if artists
/// are already publishing the next revision to the checkout.
pub(super) fn delivery_roots() -> [PathBuf; 2] {
    let original = std::env::var_os("EMPIRE_VAT_SOURCE_ROOT")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from(env!("CARGO_MANIFEST_DIR")))
        .join("assets");
    let packed =
        PathBuf::from(std::env::var_os("EMPIRE_VAT_PACKAGE_ROOT").expect("missing package path"))
            .join("assets");
    assert_ne!(
        original.canonicalize().unwrap(),
        packed.canonicalize().unwrap()
    );
    [original, packed]
}

/// A universal package must match each adapter's source path. A PNG-only
/// package must match the non-BC path even when moved to a BC-capable PC.
#[test]
#[ignore = "set EMPIRE_VAT_PACKAGE_ROOT to the directory containing the new assets/"]
fn delivered_models_match_bevy_material_images() {
    let [source, packed] = delivery_roots();
    let manifest: Value =
        serde_json::from_slice(&fs::read(packed.join("texture-formats.json")).unwrap()).unwrap();
    let png_only = ["support/version.json", "ready.json"]
        .map(|file| packed.parent().unwrap().join(file))
        .into_iter()
        .find(|file| file.is_file())
        .is_some_and(|file| {
            serde_json::from_slice::<Value>(&fs::read(file).unwrap()).unwrap()["profile"] == "png"
        });
    let timings = std::env::var("EMPIRE_VAT_TIMINGS").ok();
    let reverse = usize::from(timings.as_deref() == Some("2"));
    for support in [CompressedImageFormats::BC, CompressedImageFormats::NONE] {
        let reference = if png_only {
            CompressedImageFormats::NONE
        } else {
            support
        };
        let mut apps = [
            make_app(&source, reference, true),
            make_app(&packed, support, true),
        ];
        let mut elapsed = [Duration::ZERO; 2];
        let (mut count, mut slots, mut bytes) = (0usize, 0usize, 0usize);
        for (name, model) in manifest["models"].as_object().unwrap() {
            if !png_only && !model["pngFallbacks"].is_array() {
                continue;
            }
            let mut handles = [None, None];
            let mut times = [Duration::ZERO; 2];
            let first = (count + reverse) % 2;
            for i in [first, 1 - first] {
                let start = Instant::now();
                handles[i] = Some(load_model(&mut apps[i], name));
                times[i] = start.elapsed();
                elapsed[i] += times[i];
            }
            let (before, bindings) = (bytes, slots);
            let [left, right] = [0, 1].map(|i| {
                let world = apps[i].world();
                let gltf = world
                    .resource::<Assets<Gltf>>()
                    .get(handles[i].as_ref().unwrap())
                    .unwrap();
                let materials = world.resource::<Assets<GltfMaterial>>();
                let images = world.resource::<Assets<Image>>();
                gltf.materials
                    .iter()
                    .flat_map(|handle| {
                        let material = materials.get(handle).unwrap();
                        [
                            &material.base_color_texture,
                            &material.normal_map_texture,
                            &material.metallic_roughness_texture,
                            &material.occlusion_texture,
                            &material.emissive_texture,
                        ]
                        .map(|texture| texture.as_ref().map(|id| images.get(id).unwrap()))
                    })
                    .collect::<Vec<_>>()
            });
            assert_eq!(left.len(), right.len(), "{name}");
            for (a, b) in left.into_iter().zip(right) {
                assert_eq!(a.is_some(), b.is_some(), "{name}");
                if let (Some(a), Some(b)) = (a, b) {
                    assert_eq!(
                        a.texture_descriptor.size, b.texture_descriptor.size,
                        "{name}"
                    );
                    assert_eq!(
                        a.texture_descriptor.format, b.texture_descriptor.format,
                        "{name}"
                    );
                    assert_eq!(
                        a.texture_descriptor.mip_level_count, b.texture_descriptor.mip_level_count,
                        "{name}"
                    );
                    assert_eq!(a.sampler, b.sampler, "{name}");
                    assert!(a.data == b.data, "{name}");
                    bytes += a.data.as_ref().unwrap().len();
                    slots += 1;
                }
            }
            if timings.is_some() {
                let mode = if support.contains(CompressedImageFormats::BC) {
                    "bc7"
                } else {
                    "png"
                };
                println!(
                    "MODEL_NS {mode} {name} {first} {} {} {} {}",
                    slots - bindings,
                    bytes - before,
                    times[0].as_nanos(),
                    times[1].as_nanos()
                );
            }
            count += 1;
            drop(handles);
            for app in &mut apps {
                app.update();
                app.update();
            }
        }
        assert!(count > 0 && slots > 0 && bytes > 0);
        println!(
            "{support:?} · {count} GLBs · {slots} bindings · {bytes} bound bytes equal · original, packed through Bevy {elapsed:?}"
        );
    }
}

#[test]
fn portable_glb_needs_no_png_read_until_the_gpu_or_page_requires_it() {
    for (case, support, page, packed) in [
        ("fast", CompressedImageFormats::BC, true, true),
        ("bc-only", CompressedImageFormats::BC, true, true),
        ("missing", CompressedImageFormats::BC, false, false),
        ("fallback", CompressedImageFormats::NONE, true, false),
    ] {
        let scratch = setup(case);
        let root = &scratch.0;
        let file = "models/v2/swatch.glb";
        let texture = "textures/v2/swatch.ktx2";
        let digest = "b".repeat(64);
        let png = include_bytes!("fixtures/swatch.png");
        if page {
            fs::write(root.join(texture), include_bytes!("fixtures/swatch.ktx2")).unwrap();
        }
        if !packed {
            fs::create_dir(root.join("textures/fallback")).unwrap();
            fs::write(root.join(format!("textures/fallback/{digest}.png")), png).unwrap();
        }
        let doc = json!({
            "asset":{"version":"2.0"},
            "buffers":[{"byteLength":4}], "bufferViews":[{"buffer":0,"byteLength":4}],
            "images":[{"uri":format!("../../{texture}")}],
            "samplers":[{"magFilter":9729,"minFilter":9987,"wrapS":33071}],
            "textures":[{"source":0,"sampler":0}],
            "materials":[{"pbrMetallicRoughness":{"baseColorTexture":{"index":0}}}]
        });
        let glb = Glb {
            header: Header {
                magic: *b"glTF",
                version: 2,
                length: 0,
            },
            json: Cow::Owned(serde_json::to_vec(&doc).unwrap()),
            bin: Some(Cow::Borrowed(&[0; 4])),
        };
        fs::write(
            root.join(file),
            transport::fixture(&glb.to_vec().unwrap(), &[]),
        )
        .unwrap();
        fs::write(
            root.join(format!("{file}.meta")),
            r#"(meta_format_version:"1.0",asset:Load(loader:"empire::MappedGltfLoader",settings:()))"#,
        ).unwrap();
        let mut mapping = json!({"schemaVersion":1,"models":{file:{"pngFallbacks":[{
            "imageIndex":0,"ktx2":texture,"digest":digest,"pngChunks":png_chunks(png).unwrap()
        }]}}});
        if case == "bc-only" {
            mapping["models"] = json!({});
        }
        fs::write(
            root.join("texture-formats.json"),
            serde_json::to_vec(&mapping).unwrap(),
        )
        .unwrap();
        let (app, handle) = load(root, file, support);
        let world = app.world();
        let model = world.resource::<Assets<Gltf>>().get(&handle).unwrap();
        let material = world
            .resource::<Assets<GltfMaterial>>()
            .get(&model.materials[0])
            .unwrap();
        let texture = material.base_color_texture.as_ref().unwrap();
        let image = world.resource::<Assets<Image>>().get(texture).unwrap();
        let path = world
            .resource::<AssetServer>()
            .get_path(texture.id())
            .unwrap();
        let expected = if packed {
            TextureFormat::Bc7RgbaUnormSrgb
        } else {
            TextureFormat::Rgba8UnormSrgb
        };
        assert_eq!(image.texture_descriptor.format, expected, "{case}");
        assert_eq!(path.label(), (!packed).then_some("Texture0"), "{case}");
        let ImageSampler::Descriptor(sampler) = &image.sampler else {
            panic!("missing sampler")
        };
        assert_eq!(sampler.address_mode_u, ImageAddressMode::ClampToEdge);
    }
}
