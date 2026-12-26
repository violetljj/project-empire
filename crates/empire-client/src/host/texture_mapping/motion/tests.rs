use super::super::tests::{asset_app, delivery_roots, setup};
use super::*;
use bevy::asset::RenderAssetUsages;
use bevy::image::{CompressedImageFormats, ImageSampler};
use bevy::prelude::*;
use empire_render::vat::PackedBake;
use std::{
    fs,
    time::{Duration, Instant},
};

// Two 3-frame tracks shared by four vertex IDs across two atlas lanes.
// These checksummed Zstd frames use a literal block for easy inspection.
const POSITION: &[u8] = &[
    40, 181, 47, 253, 36, 74, 81, 2, 0, 86, 65, 84, 50, 2, 0, 6, 0, 3, 0, 3, 0, 2, 0, 0, 0, 0, 0,
    0, 0, 1, 0, 1, 0, 0, 0, 78, 34, 15, 0, 1, 0, 8, 0, 58, 80, 0, 0, 0, 0, 0, 0, 68, 116, 16, 16,
    0, 0, 0, 0, 2, 11, 0, 0, 0, 0, 0, 0, 6, 2, 0, 0, 0, 0, 0, 0, 0, 14, 0, 0, 0, 0, 0, 0, 220, 219,
    245, 247,
];
const NORMAL: &[u8] = &[
    40, 181, 47, 253, 36, 58, 209, 1, 0, 86, 65, 84, 50, 2, 0, 6, 0, 3, 0, 2, 0, 2, 0, 0, 0, 0, 0,
    0, 0, 1, 0, 1, 0, 0, 0, 78, 34, 15, 0, 1, 0, 8, 0, 58, 80, 0, 0, 0, 0, 0, 0, 2, 11, 0, 0, 0, 0,
    0, 0, 6, 2, 0, 0, 0, 0, 0, 0, 191, 48, 137, 176,
];
const SHARED: &[u8] = &[
    40, 181, 47, 253, 36, 87, 185, 2, 0, 86, 65, 84, 50, 2, 0, 6, 0, 3, 0, 2, 0, 2, 0, 0, 0, 1, 0,
    1, 0, 0, 0, 0, 0, 1, 0, 1, 0, 0, 0, 4, 150, 76, 62, 173, 214, 32, 187, 7, 59, 165, 153, 180,
    252, 211, 202, 220, 91, 219, 43, 74, 168, 15, 187, 124, 72, 80, 130, 157, 13, 202, 59, 25, 23,
    154, 243, 0, 117, 110, 105, 116, 96, 0, 2, 8, 154, 0, 0, 0, 9, 0, 0, 0, 8, 0, 0, 0, 104, 234,
    223, 219,
];
// The two vertices in the first lane share a normal but not a position.
const SPLIT: &[u8] = &[
    40, 181, 47, 253, 36, 87, 185, 2, 0, 86, 65, 84, 50, 2, 0, 6, 0, 3, 0, 2, 0, 2, 0, 0, 0, 1, 0,
    1, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 4, 150, 76, 62, 173, 214, 32, 187, 7, 59, 165, 153, 180,
    252, 211, 202, 220, 91, 219, 43, 74, 168, 15, 187, 124, 72, 80, 130, 157, 13, 202, 59, 25, 23,
    154, 243, 0, 117, 110, 105, 116, 96, 0, 2, 8, 154, 0, 0, 0, 9, 0, 0, 0, 8, 0, 0, 0, 55, 96,
    151, 127,
];
const PAGE: &[u8] = &[
    40, 181, 47, 253, 36, 16, 129, 0, 0, 78, 15, 1, 8, 58, 0, 0, 0, 2, 0, 0, 0, 6, 0, 0, 0, 23,
    154, 243, 0,
];
const OTHER_PAGE: &[u8] = &[
    40, 181, 47, 253, 36, 16, 129, 0, 0, 96, 0, 2, 8, 154, 0, 0, 0, 9, 0, 0, 0, 8, 0, 0, 0, 17,
    188, 123, 32,
];

#[test]
fn tracks_restore_angular_wrap_seams_and_linear_texture_formats() {
    let samples = [
        [16639u16, 5, 2, 65535],
        [16640, 5, 4, 65535],
        [16641, 3, 12, 65535],
        [16643, 0, 2, 65535],
        [16644, 4, 22, 65535],
        [16641, 65535, 7, 65535],
    ];
    for (bytes, format, channels, usage) in [
        (
            POSITION,
            TextureFormat::Rgba16Unorm,
            4,
            RenderAssetUsages::MAIN_WORLD,
        ),
        (
            NORMAL,
            TextureFormat::Rg16Unorm,
            2,
            RenderAssetUsages::RENDER_WORLD,
        ),
    ] {
        let settings = ImageLoaderSettings {
            sampler: ImageSampler::nearest(),
            asset_usage: usage,
            ..default()
        };
        let (atlas, pages) = decode_local(bytes).unwrap();
        assert!(pages.is_empty());
        let image = atlas.image(&settings);
        assert_eq!(image.texture_descriptor.format, format);
        assert_eq!(image.asset_usage, usage);
        assert_eq!(image.sampler, ImageSampler::nearest());
        assert_eq!((image.width(), image.height()), (2, 6));
        let expected: Vec<u8> = [0, 1, 2, 3, 4, 5, 1, 0, 3, 2, 5, 4]
            .into_iter()
            .flat_map(|i| samples[i][..channels].iter().flat_map(|v| v.to_ne_bytes()))
            .collect();
        assert_eq!(image.data.as_ref().unwrap(), &expected);
    }
}

#[test]
fn corrupt_motion_cannot_overrun_the_atlas_or_silently_change_a_pose() {
    for offset in [0, 9, 13, 21, 25, 33, POSITION.len() - 1] {
        let mut data = POSITION.to_vec();
        data[offset] ^= 0xff;
        assert!(decode_local(&data).is_err(), "corruption at {offset}");
    }
    assert!(decode_local(&POSITION[..POSITION.len() - 1]).is_err());
    assert!(decode_local(&[POSITION, &[0]].concat()).is_err());
}

#[test]
fn shared_pages_restore_seams_and_reject_swaps() {
    let (mut atlas, pages) = decode_local(SHARED).unwrap();
    let [page] = &pages[..] else {
        panic!("expected one shared page")
    };
    assert!(page.path.starts_with("vat/unit/normals."));
    assert!(page.path.ends_with(".evp"));
    assert!(atlas.load_page(page, OTHER_PAGE, None).is_err());
    assert!(
        atlas
            .load_page(page, &PAGE[..PAGE.len() - 1], None)
            .is_err()
    );
    atlas.load_page(page, PAGE, None).unwrap();
    assert_eq!(atlas.data, decode_local(NORMAL).unwrap().0.data);
}

#[test]
fn typed_pair_loader_matches_full_pixels_with_shared_pages_odd_frames_and_padding() {
    for (case, normal, height) in [("dense", SHARED, 3), ("split", SPLIT, 6)] {
        let scratch = setup(case);
        let dir = scratch.0.join("vat/unit");
        fs::create_dir_all(&dir).unwrap();
        fs::write(dir.join("vat.json"), br#"{"vertices":3}"#).unwrap();
        fs::write(dir.join("positions.evat"), POSITION).unwrap();
        fs::write(dir.join("normals.evat"), normal).unwrap();
        let (_, pages) = decode_local(normal).unwrap();
        fs::write(scratch.0.join(&pages[0].path), PAGE).unwrap();
        let mut app = asset_app(&scratch.0, CompressedImageFormats::NONE);
        let full = ["positions", "normals"]
            .map(|layer| load_image(&mut app, format!("vat/unit/{layer}.evat")));
        let (packed, _) = check_pair(&mut app, "unit", full);
        assert_eq!(packed, 2 * height * 10);
    }
}

fn check_pair(app: &mut App, unit: &str, full: [Image; 2]) -> (usize, Duration) {
    let server = app.world().resource::<AssetServer>().clone();
    let start = Instant::now();
    let handle: Handle<PackedBake> = server.load(format!("vat/{unit}/vat.json"));
    while !server.is_loaded_with_dependencies(handle.id()) {
        let state = server.load_state(handle.id());
        assert!(
            !state.is_failed() && start.elapsed() < Duration::from_secs(30),
            "{unit}: {state:?}"
        );
        app.update();
        std::thread::sleep(Duration::from_millis(1));
    }
    app.update();
    let elapsed = start.elapsed();
    let bake = app
        .world_mut()
        .resource_mut::<Assets<PackedBake>>()
        .remove(handle.id())
        .unwrap();
    let mut images = app.world_mut().resource_mut::<Assets<Image>>();
    let pos = images.remove(bake.positions.id()).unwrap();
    let norm = images.remove(bake.normals.id()).unwrap();
    assert_eq!(pos.texture_descriptor.format, TextureFormat::Rgba16Unorm);
    assert_eq!(norm.texture_descriptor.format, TextureFormat::R16Unorm);
    assert_eq!(pos.texture_descriptor.size, norm.texture_descriptor.size);
    let layout = bake.layout;
    for img in [&pos, &norm] {
        assert_eq!(img.asset_usage, RenderAssetUsages::RENDER_WORLD);
        assert_eq!(img.sampler, ImageSampler::nearest());
        assert_eq!(
            (img.width() as usize, img.height() as usize),
            (layout.width, layout.height)
        );
    }
    let [p, n] = full;
    let p = p.data.unwrap();
    let n = n.data.unwrap();
    let x = pos.data.unwrap();
    let y = norm.data.unwrap();
    let (old_p, old_n) = (p.as_chunks::<8>().0, n.as_chunks::<4>().0);
    let (new_p, new_n) = (x.as_chunks::<8>().0, y.as_chunks::<2>().0);
    let w = layout.source_width;
    for (lane, ids) in layout.columns.chunks(w).enumerate() {
        for frame in 0..layout.frames {
            let start = (lane * layout.frames + frame) * w;
            for (i, &id) in ids.iter().enumerate() {
                let a = start + i;
                let b = ((id >> 16) as usize + frame) * layout.width + (id & 65535) as usize;
                assert!(
                    old_p[a][..6] == new_p[b][..6]
                        && old_n[a][..2] == new_n[b]
                        && old_n[a][2..] == new_p[b][6..],
                    "{unit}: lane {lane} frame {frame} index {i}"
                );
            }
        }
    }
    (x.len() + y.len(), elapsed)
}

fn load_image(app: &mut App, name: String) -> Image {
    let server = app.world().resource::<AssetServer>().clone();
    let handle: Handle<Image> = server
        .load_builder()
        .with_settings(|s: &mut ImageLoaderSettings| {
            s.asset_usage = RenderAssetUsages::MAIN_WORLD;
            s.is_srgb = false;
            s.expand_grayscale = false;
            s.sampler = ImageSampler::nearest();
        })
        .load(name.clone());
    let start = Instant::now();
    while !server.is_loaded_with_dependencies(handle.id()) {
        let state = server.load_state(handle.id());
        assert!(
            !state.is_failed() && start.elapsed() < Duration::from_secs(30),
            "{name}: {state:?}"
        );
        app.update();
        std::thread::sleep(Duration::from_millis(1));
    }
    app.update();
    app.world_mut()
        .resource_mut::<Assets<Image>>()
        .remove(handle.id())
        .unwrap()
}

/// Use Bevy's ordinary PNG decoder and the actual packaged loader registration.
#[test]
#[ignore = "set EMPIRE_VAT_PACKAGE_ROOT to the directory containing the new assets/"]
fn packed_atlases_equal_bevy_png_pixels() {
    let [source, packed] = delivery_roots();
    let mut coupled = asset_app(&packed, CompressedImageFormats::NONE);
    let (mut paired, mut tight, mut pair_time) = (0usize, 0usize, Duration::ZERO);
    let mut apps = [&source, &packed].map(|p| asset_app(p, CompressedImageFormats::NONE));
    let (mut count, mut pixels, mut elapsed) = (0usize, 0usize, [Duration::ZERO; 2]);
    let verbose = std::env::var_os("EMPIRE_VAT_TIMINGS").is_some();
    for folder in fs::read_dir(packed.join("vat")).unwrap() {
        let folder = folder.unwrap();
        let mut full = Vec::new();
        for layer in ["positions", "normals"] {
            let path = folder.path().join(format!("{layer}.evat"));
            if !path.is_file() {
                continue;
            }
            let name = format!("vat/{}/{layer}", folder.file_name().to_str().unwrap());
            let mut images = [None, None];
            let mut costs = [Duration::ZERO; 2];
            // ABBA: alternate the first reader *within* each layer as well as
            // across units. Never overlap the two decodes.
            let first = (count + count / 2) % 2;
            for i in [first, 1 - first] {
                let path = format!("{name}.{}", ["png", "evat"][i]);
                let start = Instant::now();
                images[i] = Some(load_image(&mut apps[i], path));
                costs[i] = start.elapsed();
                elapsed[i] += costs[i];
            }
            let [original, decoded] = images.map(Option::unwrap);
            assert_eq!(
                original.texture_descriptor.size, decoded.texture_descriptor.size,
                "{name}"
            );
            assert_eq!(
                original.texture_descriptor.format, decoded.texture_descriptor.format,
                "{name}"
            );
            assert_eq!(original.sampler, decoded.sampler, "{name}");
            assert_eq!(original.asset_usage, decoded.asset_usage, "{name}");
            assert!(original.data == decoded.data, "{name}");
            count += 1;
            let bytes = decoded.data.as_ref().unwrap().len();
            full.push(decoded);
            pixels += bytes;
            if verbose {
                println!(
                    "VAT_NS {name} {bytes} {} {}",
                    costs[0].as_nanos(),
                    costs[1].as_nanos()
                );
            }
        }
        if let Ok(pair) = full.try_into() {
            let unit = folder.file_name();
            let unit = unit.to_str().unwrap();
            let (size, time) = check_pair(&mut coupled, unit, pair);
            paired += 1;
            tight += size;
            pair_time += time;
            if verbose {
                println!("PAIR_NS {unit} {size} {}", time.as_nanos());
            }
        }
    }
    assert!(count > 0 && paired > 0);
    println!("{paired} sets · {tight} compact bytes equal · direct paired view {pair_time:?}");
    println!("{count} atlases · {pixels} decoded bytes equal · PNG, VAT2 through Bevy {elapsed:?}");
}

#[test]
fn residual_lanes_wrap_independently_for_all_words_in_both_frames() {
    let mut sum = 0u64;
    let mut expected = [0u16; 3];
    for x in 0..=u16::MAX {
        let low = [x, x.wrapping_mul(21), x.rotate_left(11)];
        let high = [x.reverse_bits(), !x, x.wrapping_add(0x8000)];
        let bytes = std::array::from_fn(|i| {
            let mut word = 0;
            for (c, (a, b)) in low.into_iter().zip(high).enumerate() {
                let pair = (a >> (4 * i) & 15) | (b >> (4 * i) & 15) << 4;
                word |= u64::from(pair) << (24 * c);
            }
            word
        });
        for (delta, lanes) in [(residual::<0>(bytes), low), (residual::<4>(bytes), high)] {
            sum = sum.wrapping_add(delta) & MASK;
            for (value, n) in expected.iter_mut().zip(lanes) {
                let signed = if n & 1 == 0 { n >> 1 } else { !(n >> 1) };
                *value = value.wrapping_add(signed);
            }
            assert_eq!(channels::<3>(sum), expected);
            assert_eq!(channels::<2>(sum), [expected[0], expected[1]]);
        }
    }
}
