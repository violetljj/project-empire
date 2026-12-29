//! Read-only fallback for the checkout. Physical files, logical names,
//! metadata, directory reads and the runtime watcher keep Bevy's semantics.
use bevy::asset::{
    AssetApp,
    io::{
        AssetReader, AssetReaderError, AssetSourceBuilder, AssetSourceId, PathStream, Reader,
        file::FileAssetReader,
    },
};
use bevy::prelude::App;
use serde_json::Value;
use std::{
    collections::BTreeMap,
    fs,
    io::ErrorKind,
    path::{Path, PathBuf},
    sync::OnceLock,
    time::UNIX_EPOCH,
};

struct Reference {
    file: PathBuf,
    size: u64,
    modified: u128,
}

fn source_path(key: &str) -> Option<PathBuf> {
    let id = |name: &str| {
        !name.is_empty()
            && name
                .bytes()
                .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == b'_')
    };
    let map = |name: &str| {
        name.strip_suffix(".png").is_some_and(|layer| {
            !layer.is_empty() && layer.bytes().all(|c| c.is_ascii_lowercase() || c == b'_')
        })
    };
    match key.split('/').collect::<Vec<_>>().as_slice() {
        ["vat", unit, "positions.png" | "normals.png"]
            if unit.strip_prefix("v2_").is_some_and(id) =>
        {
            Some(Path::new("blender/v2/authoring/desktop").join(key))
        }
        ["materials", material, layer] if id(material) && map(layer) => {
            Some(Path::new("materials/shared").join(material).join(layer))
        }
        ["materials", "trims", trim, layer] if id(trim) && map(layer) => Some(key.into()),
        _ => None,
    }
}

struct Checkout {
    root: PathBuf,
    files: BTreeMap<PathBuf, Reference>,
}

impl Checkout {
    fn open(root: &Path) -> Option<Self> {
        let root = root.canonicalize().ok()?;
        let repo = root.parent()?.parent()?.parent()?;
        if !root.ends_with("crates/empire-client/assets") || !repo.join("Cargo.toml").is_file() {
            return None;
        }
        let sources = repo.join("packages/assets-gen");
        let data: Value =
            serde_json::from_slice(&fs::read(root.join(".desktop-cache/checkout-png.json")).ok()?)
                .ok()?;
        if data["version"] != 1 {
            return None;
        }
        let mut files = BTreeMap::new();
        for (key, value) in data["files"].as_object()? {
            let Some(relative) = source_path(key) else {
                continue;
            };
            files.insert(
                key.into(),
                Reference {
                    file: sources.join(relative),
                    size: value["bytes"].as_u64()?,
                    modified: value["mtimeNs"].as_str()?.parse().ok()?,
                },
            );
        }
        Some(Self { root, files })
    }

    fn resolve(&self, path: &Path) -> Option<&Path> {
        let entry = self.files.get(path)?;
        let file = &entry.file;
        let info = file.metadata().ok()?;
        let mtime = info.modified().ok()?.duration_since(UNIX_EPOCH).ok()?;
        if info.len() == entry.size
            && mtime.as_nanos() == entry.modified
            && file.canonicalize().ok()? == *file
        {
            return Some(file);
        }
        bevy::log::warn!("Checkout image changed: {path:?}; run pnpm assets:desktop and restart");
        None
    }
}

static CHECKOUT: OnceLock<Option<Checkout>> = OnceLock::new();

pub(crate) fn metadata(root: &Path, path: &Path) -> Option<fs::Metadata> {
    match fs::metadata(root.join(path)) {
        Ok(info) => Some(info),
        Err(e) if e.kind() == ErrorKind::NotFound => {
            let checkout = CHECKOUT.get()?.as_ref()?;
            if root.canonicalize().ok()? != checkout.root {
                return None;
            }
            checkout.resolve(path)?.metadata().ok()
        }
        Err(_) => None,
    }
}

struct CheckoutReader(FileAssetReader, &'static Checkout);

impl AssetReader for CheckoutReader {
    async fn read<'a>(&'a self, path: &'a Path) -> Result<impl Reader + 'a, AssetReaderError> {
        match self.0.read(path).await {
            Err(AssetReaderError::NotFound(missing)) => match self.1.resolve(path) {
                Some(file) => self.0.read(file).await,
                None => Err(AssetReaderError::NotFound(missing)),
            },
            result => result,
        }
    }

    async fn read_meta<'a>(&'a self, path: &'a Path) -> Result<impl Reader + 'a, AssetReaderError> {
        self.0.read_meta(path).await
    }

    async fn read_directory<'a>(
        &'a self,
        path: &'a Path,
    ) -> Result<Box<PathStream>, AssetReaderError> {
        self.0.read_directory(path).await
    }

    async fn is_directory<'a>(&'a self, path: &'a Path) -> Result<bool, AssetReaderError> {
        self.0.is_directory(path).await
    }
}

/// Register before AssetPlugin. Standalone and custom roots stay unchanged.
pub fn register(app: &mut App, path: &str) {
    let root = FileAssetReader::new(path).root_path().clone();
    let Some(checkout) = CHECKOUT.get_or_init(|| Checkout::open(&root)) else {
        return;
    };
    if root.canonicalize().as_ref().ok() != Some(&checkout.root) {
        return;
    }
    let builder = AssetSourceBuilder::platform_default(path, None)
        .with_reader(move || Box::new(CheckoutReader(FileAssetReader::new(&root), checkout)));
    app.register_asset_source(AssetSourceId::Default, builder);
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn maps_only_known_checkout_layers() {
        for (path, expected) in [
            (
                "vat/v2_rider/positions.png",
                "blender/v2/authoring/desktop/vat/v2_rider/positions.png",
            ),
            (
                "materials/grass/normal.png",
                "materials/shared/grass/normal.png",
            ),
            (
                "materials/trims/straw/orm.png",
                "materials/trims/straw/orm.png",
            ),
        ] {
            assert_eq!(source_path(path).as_deref(), Some(Path::new(expected)));
        }
        for path in [
            "vat/../../positions.png",
            "vat/v2_/normals.png",
            "materials/../normal.png",
            "materials/trims/a/b.exe",
            "vat/v2_unit/vat.json",
            "materials/a\\b/orm.png",
        ] {
            assert!(source_path(path).is_none());
        }
    }
}
