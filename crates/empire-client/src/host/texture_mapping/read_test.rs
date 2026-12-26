//! Separate loader scheduling and file reads from PNG/GLP/VAT decoding.
//! This is an opt-in diagnostic on a real deployment, not a timing gate.
use super::{FileAssetReader, Reader, tests::delivery_roots};
use bevy::asset::io::AssetReader;
use bevy::tasks::block_on;
use std::time::Instant;
use std::{fs, io, path::Path};

async fn chunks(reader: &mut impl Reader) -> io::Result<Vec<u8>> {
    let mut buf = vec![0; 32 << 10];
    let mut used = 0;
    loop {
        if used == buf.len() {
            buf.resize(used + used.min(256 << 10), 0);
        }
        let n = bevy::asset::AsyncReadExt::read(reader, &mut buf[used..]).await?;
        if n == 0 {
            buf.truncate(used);
            return Ok(buf);
        }
        used += n;
    }
}

fn read(reader: &FileAssetReader, file: &Path, mode: usize) -> Vec<u8> {
    if mode == 2 {
        return fs::read(file).unwrap();
    }
    block_on(async {
        let mut input = reader
            .read(file.strip_prefix(reader.root_path()).unwrap())
            .await
            .unwrap();
        if mode == 1 {
            return chunks(&mut input).await.unwrap();
        }
        let mut output = Vec::new();
        input.read_to_end(&mut output).await.unwrap();
        output
    })
}

#[test]
#[ignore = "set EMPIRE_VAT_PACKAGE_ROOT to an unpacked universal deployment"]
fn sample_desktop_page_readers() {
    let [_, root] = delivery_roots();
    let reader = FileAssetReader::new(&root);
    for (kind, dir) in [
        ("png", "textures/fallback"),
        ("glb", "models/v2"),
        ("evat", "vat"),
    ] {
        let files = |path| fs::read_dir(path).unwrap().map(|item| item.unwrap().path());
        let folder = root.join(dir);
        if !folder.is_dir() {
            continue;
        }
        let mut pages = if kind == "evat" {
            files(folder)
                .filter(|p| p.is_dir())
                .flat_map(files)
                .collect::<Vec<_>>()
        } else {
            files(folder).collect()
        };
        pages.retain(|p| p.extension().is_some_and(|ext| ext == kind));
        pages.sort();
        let mut total = 0;
        for file in pages.iter().take(96) {
            let expected = fs::read(file).unwrap(); // measure warm reads only
            total += expected.len();
            for order in [
                [0, 1, 2],
                [1, 2, 0],
                [2, 0, 1],
                [2, 1, 0],
                [1, 0, 2],
                [0, 2, 1],
            ] {
                let mut timing = [0; 3];
                for mode in order {
                    let start = Instant::now();
                    let actual = read(&reader, file, mode);
                    timing[mode] = start.elapsed().as_nanos();
                    assert!(expected == actual, "{file:?}");
                }
                println!("FILE_NS {kind} {} {timing:?}", expected.len());
            }
            if total >= 96 << 20 {
                break;
            }
        }
        assert_ne!(total, 0);
    }
}
