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

#[test]
fn desktop_glb_keeps_sampler_transform_and_missing_ktx_fallback() {
    let root = std::env::temp_dir().join(format!("empire-ktx-test-{}", std::process::id()));
    struct Scratch(PathBuf);
    impl Drop for Scratch {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }
    fs::create_dir(&root).expect("test scratch directory must be new");
    let _scratch = Scratch(root.clone());
    fs::create_dir_all(root.join("models/v2")).unwrap();
    fs::create_dir_all(root.join("textures/v2")).unwrap();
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
    app.insert_resource(CompressedImageFormatSupport(CompressedImageFormats::BC));
    app.register_asset_loader(ImageLoader::new(CompressedImageFormats::BC));
    app.finish();
    app.cleanup();
    let server = app.world().resource::<AssetServer>().clone();
    let handle: Handle<Gltf> = server.load(file);
    let start = Instant::now();
    while !server.is_loaded_with_dependencies(handle.id()) {
        assert!(
            start.elapsed() < Duration::from_secs(5),
            "glb state: {:?}",
            server.load_state(handle.id())
        );
        app.update();
        thread::sleep(Duration::from_millis(1));
    }
    app.update();
    let world = app.world();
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
